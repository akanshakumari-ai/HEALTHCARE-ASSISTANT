from .base import BaseAgent
from shared_state import SharedState

_EMERGENCY_KEYWORDS = [
    "chest pain", "heart attack", "cardiac arrest", "stroke",
    "can't breathe", "cannot breathe", "not breathing", "difficulty breathing",
    "unconscious", "fainted", "loss of consciousness",
    "severe bleeding", "uncontrolled bleeding",
    "anaphylaxis", "severe allergic reaction",
    "poisoning", "overdose", "choking",
]

_ECG_KEYWORDS = [
    "chest pain", "chest tightness", "palpitations", "heart racing",
    "irregular heartbeat", "shortness of breath", "chest pressure",
    "arm pain", "jaw pain", "heart attack", "angina",
    "chest discomfort", "racing heart", "skipping beats",
]

_AI_SYSTEM = """You are a medical emergency triage AI. Assess the patient situation and return ONLY valid JSON (no markdown):
{
  "is_emergency": false,
  "ecg_needed": false,
  "emergency_reason": "brief clinical reason if emergency, else empty string"
}

SEVERITY SCALE reference:
  1-3  Mild     | 4-6 Moderate | 7-9 Severe | 10 Critical

Set is_emergency=true if:
  - severity >= 7 (Severe/Critical) AND cardiac/neurological/respiratory symptoms
  - chest pain radiating to arm/jaw, stroke signs (FAST), respiratory failure,
    loss of consciousness, anaphylaxis, or any immediately life-threatening condition
  - severity == 10 (Critical) regardless of symptom type

Set ecg_needed=true if:
  - any chest pain, palpitations, irregular heartbeat, shortness of breath with
    chest tightness, or suspected cardiac origin symptoms

Err on the side of caution — when uncertain, set is_emergency=true."""


class EmergencyAgent(BaseAgent):
    async def run(self, state: SharedState) -> SharedState:
        state.agent_trace.append("Emergency Triage")

        combined = f"{state.user_message} {' '.join(state.symptoms)}".lower()
        keyword_emergency = any(kw in combined for kw in _EMERGENCY_KEYWORDS)
        ecg_keyword = any(kw in combined for kw in _ECG_KEYWORDS)
        # Severe (7-9) + emergency keywords → emergency; Critical (10) → always emergency
        severity_emergency = state.severity == 10 or (state.severity >= 7 and keyword_emergency)

        needs_ai_check = keyword_emergency or severity_emergency or state.emergency_suspected

        if needs_ai_check:
            try:
                context = (
                    f"Symptoms: {state.symptoms}\n"
                    f"Severity: {state.severity}/10 ({state.severity_level})\n"
                    f"Category: {state.symptom_category}\n"
                    f"Duration: {state.duration}\n"
                    f"Patient message: {state.user_message}"
                )
                raw = await self.call_llm_with_retry(_AI_SYSTEM, context, temperature=0.0)
                data = self.parse_json_safe(raw)
                if data:
                    state.is_emergency    = bool(data.get("is_emergency", keyword_emergency or severity_emergency))
                    state.ecg_needed      = bool(data.get("ecg_needed", ecg_keyword))
                    state.emergency_reason= data.get("emergency_reason", "")
                else:
                    raise ValueError("Empty AI response after retries")
            except Exception as exc:
                # ── RECOVERY: pure rule-based fallback ──────────────
                recovery_note = f"EmergencyAgent: LLM unavailable ({type(exc).__name__}), using rule-based fallback"
                state.recovery_log.append(recovery_note)
                state.errors["EmergencyAgent"] = str(exc)
                print(f"[EmergencyAgent] {recovery_note}")
                state.is_emergency     = keyword_emergency or severity_emergency
                state.ecg_needed       = ecg_keyword
                state.emergency_reason = "Determined via keyword + severity rules (AI unavailable)"
                state.agent_trace[-1] += " [recovered]"
        else:
            state.is_emergency     = False
            state.ecg_needed       = ecg_keyword
            state.emergency_reason = ""

        return state
