from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


def severity_label(score: int) -> str:
    """Map 1-10 severity score to a clinical label."""
    if score == 0:  return "Unknown"
    if score <= 3:  return "Mild"
    if score <= 6:  return "Moderate"
    if score <= 9:  return "Severe"
    return "Critical"


def adjust_severity_from_patient_language(score: int, message: str) -> int:
    """
    Boost or cap severity when the patient uses explicit intensity words.
    Prevents LLM from ignoring descriptors like 'severe' or 'mild'.
    """
    msg = message.lower()

    # Critical / very high intensity
    if any(w in msg for w in (
        "unbearable", "worst pain", "worst ever", "10/10", "11/10",
        "cannot stand", "can't stand", "screaming in pain",
    )):
        return max(score, 9)

    # Severe — patient explicitly says severe/extreme
    if any(w in msg for w in (
        "severe", "severely", "extreme", "extremely", "intense",
        "excruciating", "debilitating", "terrible pain", "awful pain",
        "very bad pain", "really bad pain", "sharp pain",
    )):
        return max(score, 7)

    # Moderate
    if any(w in msg for w in ("moderate", "medium", "somewhat bad", "fairly bad")):
        return max(score, 4) if score < 4 else score

    # Mild — patient downplays symptoms
    if any(w in msg for w in ("mild", "slight", "slightly", "little", "minor", "barely", "a bit")):
        return min(score, 3)

    return score


def infer_symptom_category(message: str, symptoms: list) -> str:
    """Keyword-based specialty mapping for fallback when LLM category is wrong."""
    text = f"{message} {' '.join(symptoms)}".lower()
    rules = [
        ("Gastroenterology",  ["stomach", "abdominal", "belly", "nausea", "vomit", "diarrhea", "heartburn", "gerd", "abdomen", "gut"]),
        ("Cardiology",        ["chest pain", "heart", "palpitation", "blood pressure", "bp"]),
        ("Neurology",         ["headache", "migraine", "stroke", "numbness", "dizzy", "dizziness", "seizure"]),
        ("Pulmonology",       ["breath", "wheez", "cough", "asthma", "lung"]),
        ("Orthopedics",       ["back pain", "joint", "knee", "shoulder", "fracture", "sprain"]),
        ("Endocrinology",     ["diabetes", "thyroid", "blood sugar", "glucose"]),
    ]
    for specialty, keywords in rules:
        if any(kw in text for kw in keywords):
            return specialty
    return "General Medicine"


@dataclass
class SharedState:
    # ── Input ───────────────────────────────────────────────────────
    patient_id: str = ""
    patient_name: str = "John Doe"
    user_message: str = ""
    conversation_history: List[Dict] = field(default_factory=list)

    # ── Symptom Analysis Agent ──────────────────────────────────────
    symptoms: List[str] = field(default_factory=list)
    severity: int = 0                        # 1–10 numeric
    severity_level: str = "Unknown"          # Mild / Moderate / Severe / Critical
    symptom_category: str = "General Medicine"
    duration: str = ""
    emergency_suspected: bool = False
    brief_assessment: str = ""

    # ── Patient Records Agent ───────────────────────────────────────
    patient_history: Dict[str, Any] = field(default_factory=dict)

    # ── Doctor Search Agent ─────────────────────────────────────────
    matching_doctors: List[Dict] = field(default_factory=list)

    # ── Lab Reports Agent ───────────────────────────────────────────
    lab_reports: List[Dict] = field(default_factory=list)

    # ── Clinical Knowledge Agent (RAG) ──────────────────────────────
    clinical_guidelines: str = ""
    matched_topics: List[str] = field(default_factory=list)

    # ── Emergency Agent ─────────────────────────────────────────────
    is_emergency: bool = False
    ecg_needed: bool = False
    emergency_reason: str = ""

    # ── Lab Scheduling Agent ────────────────────────────────────────
    scheduled_lab_test: Optional[Dict] = None

    # ── Appointment Agent ───────────────────────────────────────────
    appointment: Optional[Dict] = None

    # ── Notification Agent ──────────────────────────────────────────
    notification_sent: bool = False
    notification_message: str = ""

    # ── Summary + Validator Agent ───────────────────────────────────
    doctor_summary: Dict[str, Any] = field(default_factory=dict)  # structured dict
    is_valid: bool = False
    final_response: str = ""

    # ── Pipeline tracking ───────────────────────────────────────────
    agent_trace: List[str] = field(default_factory=list)
    errors: Dict[str, str] = field(default_factory=dict)

    # ── Failure recovery log ────────────────────────────────────────
    recovery_log: List[str] = field(default_factory=list)       # technical (debug)
    recovery_log_user: List[str] = field(default_factory=list)  # patient-friendly

    # ── Planner task list ─────────────────────────────────────────────
    planner_tasks: List[Dict[str, Any]] = field(default_factory=list)

    # ── Final structured pipeline output ────────────────────────────
    pipeline_summary: Dict[str, Any] = field(default_factory=dict)
    final_json: Dict[str, Any] = field(default_factory=dict)
