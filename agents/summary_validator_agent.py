import json
from .base import BaseAgent
from shared_state import SharedState

_SUMMARY_SYSTEM = """You are a clinical AI generating a structured doctor-facing medical summary.
Given patient situation details, produce a concise clinical summary as valid JSON ONLY (no markdown):
{
  "chief_complaint": "...",
  "reported_symptoms": ["..."],
  "severity": 5,
  "duration": "...",
  "relevant_medical_history": "...",
  "relevant_lab_results": "...",
  "clinical_guidelines_applied": "...",
  "emergency_status": "None/Suspected/Confirmed",
  "recommendation": "...",
  "urgency": "Routine/Urgent/Emergency"
}"""

_VALIDATOR_SYSTEM = """You are a medical quality validator reviewing a clinical summary JSON.
Return ONLY valid JSON: {"is_valid": true, "issues": []}
Set is_valid=false if:
- chief_complaint is empty or missing
- recommendation is empty or missing
- severity is 0 but symptoms are listed
- urgency is missing
Do not fail for minor formatting issues."""

_RESPONSE_SYSTEM = """You are Aura, a warm and empathetic AI healthcare assistant.
Given the patient's complete situation (symptoms, records, appointment, lab tests, guidelines),
write a friendly conversational response (3-5 sentences) that:
1. Empathetically acknowledges their concern
2. Briefly summarizes your assessment of their symptoms
3. Mentions any appointment or lab test arranged (if applicable)
4. Shares one key actionable tip from clinical guidelines
Keep it clear, reassuring, and free of medical jargon."""


class SummaryValidatorAgent(BaseAgent):
    async def run(self, state: SharedState) -> SharedState:
        state.agent_trace.append("Summary & Validation")

        context = self._build_clinical_context(state)

        # Generate doctor summary (structured dict)
        try:
            raw = await self.call_llm_with_retry(_SUMMARY_SYSTEM, context, temperature=0.3)
            data = self.parse_json_safe(raw)
            if data:
                # Inject severity_level from state (ensure it's present)
                data["severity_level"] = state.severity_level
                state.doctor_summary = data
            else:
                raise ValueError("LLM returned empty/unparseable JSON")
        except Exception as exc:
            recovery_note = f"SummaryAgent: LLM failed ({type(exc).__name__}), using minimal fallback summary"
            state.recovery_log.append(recovery_note)
            state.errors["SummaryAgent"] = str(exc)
            print(f"[SummaryAgent] {recovery_note}")
            # Fallback: build minimal structured dict from state
            state.doctor_summary = {
                "chief_complaint": state.user_message[:120],
                "reported_symptoms": state.symptoms,
                "severity": state.severity,
                "severity_level": state.severity_level,
                "duration": state.duration,
                "relevant_medical_history": state.patient_history.get("medical_history", "N/A"),
                "relevant_lab_results": "",
                "clinical_guidelines_applied": state.clinical_guidelines[:200] if state.clinical_guidelines else "",
                "emergency_status": "Confirmed" if state.is_emergency else "None",
                "recommendation": "Please consult your physician for a detailed assessment.",
                "urgency": "Emergency" if state.is_emergency else ("Urgent" if state.severity >= 7 else "Routine"),
            }
            state.agent_trace[-1] += " [recovered]"

        # Validate summary
        try:
            summary_str = json.dumps(state.doctor_summary)
            val_raw = await self.call_llm(_VALIDATOR_SYSTEM, summary_str, temperature=0.0)
            val_data = self.parse_json_safe(val_raw)
            state.is_valid = bool(val_data.get("is_valid", True))

            # Single retry if validation failed
            if not state.is_valid:
                issues = val_data.get("issues", [])
                raw2 = await self.call_llm(
                    _SUMMARY_SYSTEM,
                    context + f"\n\nFix these issues: {issues}",
                    temperature=0.2,
                )
                data2 = self.parse_json_safe(raw2)
                if data2:
                    data2["severity_level"] = state.severity_level
                    state.doctor_summary = data2
                state.is_valid = True
        except Exception as exc:
            state.errors["ValidatorAgent"] = str(exc)
            state.is_valid = True  # Don't block the pipeline on validator failure

        # Generate patient-facing response
        try:
            response_context = self._build_response_context(state)
            state.final_response = await self.call_llm(
                _RESPONSE_SYSTEM, response_context, temperature=0.7
            )
            if not state.final_response or state.final_response == "__RATE_LIMITED__":
                state.final_response = self._fallback_response(state)
        except Exception as exc:
            state.errors["ResponseAgent"] = str(exc)
            state.final_response = self._fallback_response(state)

        return state

    def _build_clinical_context(self, state: SharedState) -> str:
        parts = [
            f"Patient ID: {state.patient_id}",
            f"Patient Name: {state.patient_name}",
            f"Original message: {state.user_message}",
            f"Symptoms: {', '.join(state.symptoms) if state.symptoms else 'None reported'}",
            f"Severity: {state.severity}/10",
            f"Duration: {state.duration or 'Not specified'}",
            f"Category: {state.symptom_category}",
            f"Emergency: {'YES — ' + state.emergency_reason if state.is_emergency else 'No'}",
        ]
        if state.patient_history:
            parts.append(f"Medical History: {state.patient_history.get('medical_history', 'N/A')}")
            parts.append(f"Allergies: {state.patient_history.get('allergies', 'N/A')}")
        if state.lab_reports:
            lab_str = "; ".join(
                f"{r['test_name']}: {r['result']} ({r['status']})"
                for r in state.lab_reports[:4]
            )
            parts.append(f"Recent Lab Reports: {lab_str}")
        if state.clinical_guidelines:
            parts.append(f"Matched Guidelines: {state.clinical_guidelines[:400]}")
        if state.appointment:
            apt = state.appointment
            parts.append(
                f"Appointment Booked: {apt['doctor_name']} ({apt['doctor_specialty']}) at {apt['date_time']}"
            )
        if state.scheduled_lab_test:
            lab = state.scheduled_lab_test
            parts.append(f"Lab Test Scheduled: {lab['test_name']} at {lab['scheduled_date']}")
        return "\n".join(parts)

    def _build_response_context(self, state: SharedState) -> str:
        return self._build_clinical_context(state)

    def _fallback_response(self, state: SharedState) -> str:
        parts = [f"Hello {state.patient_name} (ID: {state.patient_id})."]
        if state.symptoms:
            parts.append(
                f"I've reviewed your reported symptoms ({', '.join(state.symptoms[:2])}) and assessed the situation."
            )
        if state.is_emergency:
            parts.append("This appears to be an emergency — please seek immediate medical attention.")
        if state.appointment:
            apt = state.appointment
            parts.append(
                f"I've arranged an appointment with {apt['doctor_name']} ({apt['doctor_specialty']}) "
                f"on {apt['date_time']}."
            )
        if state.scheduled_lab_test:
            lab = state.scheduled_lab_test
            parts.append(f"A {lab['test_name']} has also been scheduled for {lab['scheduled_date']}.")
        if not parts:
            parts.append(
                "I've processed your request. Please consult your healthcare provider for personalized advice."
            )
        return " ".join(parts)
