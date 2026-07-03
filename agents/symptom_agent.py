from .base import BaseAgent
from shared_state import (
    SharedState,
    severity_label as compute_label,
    adjust_severity_from_patient_language,
    infer_symptom_category,
)

_SYSTEM = """You are a clinical AI performing symptom extraction and triage.
Analyze the patient message and return ONLY a valid JSON object (no markdown, no extra text):
{
  "symptoms": ["symptom1", "symptom2"],
  "severity": 5,
  "symptom_category": "General Medicine",
  "duration": "2 days",
  "emergency_suspected": false,
  "brief_assessment": "1-2 sentence patient-friendly note"
}

SEVERITY SCALE (1-10) — YOU MUST HONOR THE PATIENT'S OWN WORDS:
  1-3  Mild      — minor discomfort, manageable at home
  4-6  Moderate  — notable symptoms, medical attention soon
  7-9  Severe    — significant pain/impairment, prompt care required
  10   Critical  — life-threatening, call 911 immediately

CRITICAL RULES FOR severity:
  - If patient says "severe", "extreme", "intense", "excruciating", or "unbearable"
    → severity MUST be at least 7 (Severe range)
  - If patient says "mild", "slight", or "minor" → severity MUST be 1-3
  - If patient says "moderate" → severity MUST be 4-6
  - "Severe stomach pain" = severity 7 or higher, NOT mild

symptom_category must be exactly ONE of:
  Cardiology | Neurology | Pulmonology | Gastroenterology |
  Endocrinology | Orthopedics | General Medicine | Emergency Medicine

Map stomach/abdominal/belly pain → Gastroenterology.

emergency_suspected = true when:
  - chest pain radiating to arm/jaw
  - severe difficulty breathing / not breathing
  - stroke signs (FAST)
  - loss of consciousness
  - severe allergic reaction, uncontrolled bleeding
  - severity >= 8

If the message is NOT about symptoms, return:
{"symptoms":[],"severity":0,"symptom_category":"General Medicine","duration":"","emergency_suspected":false,"brief_assessment":""}"""

_EMERGENCY_KEYWORDS = [
    "chest pain", "heart attack", "cardiac arrest", "stroke",
    "can't breathe", "cannot breathe", "not breathing", "difficulty breathing",
    "unconscious", "fainted", "loss of consciousness", "severe bleeding", "anaphylaxis",
]


class SymptomAgent(BaseAgent):
    def _apply_severity_and_category(self, state: SharedState, raw_severity: int, raw_category: str):
        """Apply LLM values then correct using patient language and symptom keywords."""
        adjusted = adjust_severity_from_patient_language(raw_severity, state.user_message)
        state.severity = max(0, min(10, adjusted))
        state.severity_level = compute_label(state.severity)

        # Prefer keyword-inferred category for GI/cardiac etc. when LLM picks General Medicine
        inferred = infer_symptom_category(state.user_message, state.symptoms)
        if raw_category == "General Medicine" and inferred != "General Medicine":
            state.symptom_category = inferred
        else:
            state.symptom_category = raw_category or inferred

    async def run(self, state: SharedState) -> SharedState:
        state.agent_trace.append("Symptom Analysis")
        try:
            raw = await self.call_llm_with_retry(
                _SYSTEM,
                f"Patient message: {state.user_message}",
                temperature=0.1,
            )
            if not raw:
                raise ValueError("No response after retries")

            data = self.parse_json_safe(raw)
            if not data:
                raise ValueError("Could not parse JSON response")

            state.symptoms = data.get("symptoms", []) or [state.user_message[:80]]
            raw_severity = int(data.get("severity", 0))
            self._apply_severity_and_category(
                state,
                raw_severity,
                data.get("symptom_category", "General Medicine"),
            )
            state.duration = data.get("duration", "")
            state.emergency_suspected = bool(data.get("emergency_suspected", False))
            # Re-check emergency if severity is high after adjustment
            if state.severity >= 8:
                state.emergency_suspected = True
            state.brief_assessment = data.get("brief_assessment", "")

        except Exception as exc:
            recovery_note = f"SymptomAgent: LLM failed ({type(exc).__name__}), using keyword fallback"
            state.recovery_log.append(recovery_note)
            state.errors["SymptomAgent"] = str(exc)
            print(f"[SymptomAgent] {recovery_note}")

            msg_lower = state.user_message.lower()
            state.emergency_suspected = any(k in msg_lower for k in _EMERGENCY_KEYWORDS)
            state.symptoms = [state.user_message[:80]] if state.user_message else []

            base_severity = 9 if state.emergency_suspected else 5
            self._apply_severity_and_category(state, base_severity, "General Medicine")

            if state.emergency_suspected:
                state.symptom_category = "Emergency Medicine"

            state.agent_trace[-1] += " [recovered]"

        return state
