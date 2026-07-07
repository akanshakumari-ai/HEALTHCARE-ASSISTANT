"""
Orchestrator / Planner Agent
────────────────────────────
Coordinates all specialist agents through a shared state object.
"""

import asyncio
from shared_state import SharedState
from recovery_messages import user_friendly_recovery
from agents import (
    SymptomAgent,
    PatientRecordsAgent,
    DoctorSearchAgent,
    LabReportsAgent,
    ClinicalKnowledgeAgent,
    EmergencyAgent,
    LabSchedulingAgent,
    AppointmentAgent,
    NotificationAgent,
    SummaryValidatorAgent,
)

_AGENT_TIMEOUT = 30


class Orchestrator:
    def __init__(self, client):
        self._client = client
        self.symptom_agent           = SymptomAgent(client)
        self.records_agent           = PatientRecordsAgent(client)
        self.doctor_search_agent     = DoctorSearchAgent(client)
        self.lab_reports_agent       = LabReportsAgent(client)
        self.clinical_agent          = ClinicalKnowledgeAgent(client)
        self.emergency_agent         = EmergencyAgent(client)
        self.lab_scheduling_agent    = LabSchedulingAgent(client)
        self.appointment_agent       = AppointmentAgent(client)
        self.notification_agent      = NotificationAgent(client)
        self.summary_validator_agent = SummaryValidatorAgent(client)

    # ── Planner helpers ───────────────────────────────────────────────
    def _init_planner_tasks(self) -> list:
        return [
            {"id": 1,  "step": "Symptom Analysis",           "description": "Understand symptoms and severity",           "status": "pending", "parallel": False},
            {"id": 2,  "step": "Patient Records",            "description": "Load medical history and allergies",           "status": "pending", "parallel": True},
            {"id": 3,  "step": "Doctor Search",              "description": "Find the right specialist",                    "status": "pending", "parallel": True},
            {"id": 4,  "step": "Lab Reports",                "description": "Review recent test results",                   "status": "pending", "parallel": True},
            {"id": 5,  "step": "Clinical Knowledge (RAG)",   "description": "Match trusted treatment guidelines",           "status": "pending", "parallel": True},
            {"id": 6,  "step": "Emergency Triage",           "description": "Check for urgent or life-threatening signs", "status": "pending", "parallel": False},
            {"id": 7,  "step": "Lab Scheduling",             "description": "Schedule ECG or lab work if needed",           "status": "skipped", "parallel": False, "conditional": True},
            {"id": 8,  "step": "Appointment Booking",        "description": "Book a doctor visit",                          "status": "pending", "parallel": False},
            {"id": 9,  "step": "Notification",             "description": "Send confirmation to the patient",             "status": "pending", "parallel": False},
            {"id": 10, "step": "Summary & Validation",       "description": "Prepare clinical summary and final response",  "status": "pending", "parallel": False},
        ]

    def _set_task_status(self, state: SharedState, step: str, status: str):
        for task in state.planner_tasks:
            if task["step"] == step:
                task["status"] = status
                break

    def _log_recovery(self, state: SharedState, technical: str):
        state.recovery_log.append(technical)
        state.recovery_log_user.append(user_friendly_recovery(technical))

    def _sync_recovery_user_log(self, state: SharedState):
        """Ensure every technical recovery entry has a user-friendly counterpart."""
        while len(state.recovery_log_user) < len(state.recovery_log):
            state.recovery_log_user.append(
                user_friendly_recovery(state.recovery_log[len(state.recovery_log_user)])
            )

    def _finalize_task_from_trace(self, state: SharedState, step: str):
        """Mark task completed, recovered, or failed based on trace suffix."""
        trace_entry = next((t for t in state.agent_trace if t.startswith(step)), None)
        if trace_entry is None:
            return
        if "[recovered]" in trace_entry:
            self._set_task_status(state, step, "recovered")
        elif "[timed out]" in trace_entry or "[failed]" in trace_entry:
            self._set_task_status(state, step, "failed")
        else:
            self._set_task_status(state, step, "completed")

    # ── Safe wrappers ─────────────────────────────────────────────────
    async def _run_safe(self, agent, state: SharedState, label: str) -> SharedState:
        self._set_task_status(state, label, "running")
        try:
            result = await asyncio.wait_for(agent.run(state), timeout=_AGENT_TIMEOUT)
            self._finalize_task_from_trace(state, label)
            return result
        except asyncio.TimeoutError:
            note = f"{label}: timed out after {_AGENT_TIMEOUT}s, skipped"
            self._log_recovery(state, note)
            state.errors[label] = "TimeoutError"
            print(f"[Orchestrator] {note}")
            self._set_task_status(state, label, "failed")
            if state.agent_trace and state.agent_trace[-1] == label:
                state.agent_trace[-1] += " [timed out]"
        except Exception as exc:
            note = f"{label}: unexpected error ({type(exc).__name__}: {exc}), continuing"
            self._log_recovery(state, note)
            state.errors[label] = str(exc)
            print(f"[Orchestrator] {note}")
            self._set_task_status(state, label, "failed")
            if state.agent_trace and state.agent_trace[-1] == label:
                state.agent_trace[-1] += " [failed]"
        return state

    async def _run_parallel_safe(self, agent, state: SharedState, label: str):
        self._set_task_status(state, label, "running")
        try:
            await asyncio.wait_for(agent.run(state), timeout=_AGENT_TIMEOUT)
            self._finalize_task_from_trace(state, label)
        except asyncio.TimeoutError:
            note = f"{label}: timed out after {_AGENT_TIMEOUT}s, using empty data"
            self._log_recovery(state, note)
            state.errors[label] = "TimeoutError"
            print(f"[Orchestrator] {note}")
            self._set_task_status(state, label, "failed")
        except Exception as exc:
            note = f"{label}: error ({type(exc).__name__}), using empty data"
            self._log_recovery(state, note)
            state.errors[label] = str(exc)
            print(f"[Orchestrator] {note}")
            self._set_task_status(state, label, "failed")

    # ── Final structured outputs ──────────────────────────────────────
    def _assemble_pipeline_summary(self, state: SharedState) -> dict:
        agents_run = len([
            t for t in state.agent_trace
            if "[timed out]" not in t and "[failed]" not in t
        ])
        return {
            "status": "completed",
            "patient": state.patient_name,
            "input_message": state.user_message[:120],
            "severity": {"score": state.severity, "level": state.severity_level},
            "symptoms": state.symptoms,
            "symptom_category": state.symptom_category,
            "duration": state.duration,
            "emergency": {
                "detected": state.is_emergency,
                "ecg_needed": state.ecg_needed,
                "reason": state.emergency_reason,
            },
            "matched_guidelines": state.matched_topics,
            "appointment_booked": state.appointment is not None,
            "appointment": state.appointment,
            "lab_test_scheduled": state.scheduled_lab_test is not None,
            "lab_test": state.scheduled_lab_test,
            "notification_sent": state.notification_sent,
            "clinical_summary_valid": state.is_valid,
            "planner_tasks": state.planner_tasks,
            "pipeline": {
                "agents_run": agents_run,
                "agents_failed": len(state.errors),
                "agent_trace": state.agent_trace,
                "recovery_log": state.recovery_log,
                "recovery_log_user": state.recovery_log_user,
            },
        }

    def _build_final_json(self, state: SharedState) -> dict:
        """Complete structured JSON payload returned to the client."""
        return {
            "status": "completed",
            "patient": state.patient_name,
            "response": state.final_response,
            "severity": {
                "score": state.severity,
                "level": state.severity_level,
            },
            "symptoms": state.symptoms,
            "symptom_category": state.symptom_category,
            "duration": state.duration,
            "is_emergency": state.is_emergency,
            "emergency": {
                "detected": state.is_emergency,
                "ecg_needed": state.ecg_needed,
                "reason": state.emergency_reason,
            },
            "matched_guidelines": state.matched_topics,
            "appointment": state.appointment,
            "scheduled_lab_test": state.scheduled_lab_test,
            "notification_sent": state.notification_sent,
            "notification_message": state.notification_message,
            "doctor_summary": state.doctor_summary,
            "clinical_summary_valid": state.is_valid,
            "planner_tasks": state.planner_tasks,
            "agent_trace": state.agent_trace,
            "recovery_log_user": state.recovery_log_user,
            "recovery_log_debug": state.recovery_log,
            "errors": state.errors,
            "pipeline_summary": state.pipeline_summary,
        }

    # ── Main pipeline ─────────────────────────────────────────────────
    async def run(
        self,
        message: str,
        patient_id: str = "P001",
        patient_name: str = "John Doe",
        conversation_history: list = None,
    ) -> SharedState:
        state = SharedState(
            patient_id=patient_id,
            patient_name=patient_name,
            user_message=message,
            conversation_history=conversation_history or [],
        )
        state.planner_tasks = self._init_planner_tasks()

        # Step 1
        state = await self._run_safe(self.symptom_agent, state, "Symptom Analysis")
        self._sync_recovery_user_log(state)

        # Step 2 — parallel
        await asyncio.gather(
            self._run_parallel_safe(self.records_agent,       state, "Patient Records"),
            self._run_parallel_safe(self.doctor_search_agent, state, "Doctor Search"),
            self._run_parallel_safe(self.lab_reports_agent,   state, "Lab Reports"),
            self._run_parallel_safe(self.clinical_agent,      state, "Clinical Knowledge (RAG)"),
        )
        self._sync_recovery_user_log(state)

        # Step 3
        state = await self._run_safe(self.emergency_agent, state, "Emergency Triage")
        self._sync_recovery_user_log(state)

        # Step 4 — conditional lab scheduling
        if state.ecg_needed or state.is_emergency:
            self._set_task_status(state, "Lab Scheduling", "pending")
            state = await self._run_safe(self.lab_scheduling_agent, state, "Lab Scheduling")
        else:
            self._set_task_status(state, "Lab Scheduling", "skipped")

        # Steps 5–7
        state = await self._run_safe(self.appointment_agent, state, "Appointment Booking")
        state = await self._run_safe(self.notification_agent, state, "Notification")
        state = await self._run_safe(self.summary_validator_agent, state, "Summary & Validation")
        self._sync_recovery_user_log(state)

        state.pipeline_summary = self._assemble_pipeline_summary(state)
        state.final_json = self._build_final_json(state)

        return state
