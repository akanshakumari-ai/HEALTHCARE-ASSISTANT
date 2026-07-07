from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import os
from pathlib import Path
from typing import List, Optional, Dict, Any
from google import genai
from dotenv import load_dotenv

from database import (
    init_db,
    get_all_patients,
    get_all_appointments,
    get_all_doctors,
    get_all_lab_tests,
    get_all_notifications,
    add_patient,
    schedule_appointment,
)
from orchestrator import Orchestrator
from agents.clinical_knowledge_agent import get_knowledge_base

app = FastAPI(title="Agentic Hospital Management System")

# ── Environment ──────────────────────────────────────────────────────
ENV_PATH = Path(__file__).parent / ".env"
if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    print(f"[Startup] Loaded .env from: {ENV_PATH}")
else:
    print(f"[Startup] WARNING: .env file not found at {ENV_PATH}")

# ── Static files & DB ────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="static"), name="static")
init_db()

# ── In-memory conversation history (per-server session) ─────────────
conversation_history: List[dict] = []

# ── Gemini client factory ────────────────────────────────────────────

def get_client() -> Optional[genai.Client]:
    if ENV_PATH.exists():
        load_dotenv(dotenv_path=ENV_PATH, override=True)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


# ── Request / Response models ────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    patient_id: str = "P001"
    patient_name: str = "John Doe"


class ChatResponse(BaseModel):
    response: str
    agent: str
    # ── Pipeline metadata ──────────────────────────────────────────
    agent_trace: List[str] = []
    # ── Severity (improved scale) ──────────────────────────────────
    severity: int = 0
    severity_level: str = "Unknown"          # Mild / Moderate / Severe / Critical
    symptoms: List[str] = []
    # ── Clinical flags ─────────────────────────────────────────────
    is_emergency: bool = False
    # ── Structured outputs ─────────────────────────────────────────
    appointment: Optional[Dict[str, Any]] = None
    scheduled_lab_test: Optional[Dict[str, Any]] = None
    notification_message: str = ""
    doctor_summary: Optional[Dict[str, Any]] = None   # structured JSON dict
    matched_topics: List[str] = []
    # ── Failure recovery ───────────────────────────────────────────
    recovery_log: List[str] = []              # technical (debug)
    recovery_log_user: List[str] = []         # patient-friendly
    errors: Dict[str, str] = {}
    # ── Planner + structured JSON ──────────────────────────────────
    planner_tasks: List[Dict[str, Any]] = []
    pipeline_summary: Optional[Dict[str, Any]] = None
    final_json: Optional[Dict[str, Any]] = None


class AppointmentRequest(BaseModel):
    patient_name: str
    date_time: str
    reason: str


class PatientRequest(BaseModel):
    name: str
    age: int
    medical_history: str
    allergies: str


# ── Routes ───────────────────────────────────────────────────────────

@app.get("/")
async def serve_index():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    global conversation_history

    client = get_client()
    if not client:
        print("\n" + "=" * 50)
        print("ERROR: GEMINI_API_KEY not configured in .env")
        print("=" * 50 + "\n")
        return ChatResponse(
            response="System error: API key not configured. Please add GEMINI_API_KEY to .env",
            agent="System Error",
        )

    orchestrator = Orchestrator(client)

    try:
        state = await orchestrator.run(
            message=request.message,
            patient_id=request.patient_id,
            patient_name=request.patient_name,
            conversation_history=conversation_history,
        )
    except Exception as exc:
        print(f"[Orchestrator Error] {exc}")
        return ChatResponse(
            response="I'm experiencing technical difficulties. Please try again in a moment.",
            agent="System Error",
            errors={"orchestrator": str(exc)},
        )

    # Update conversation history
    conversation_history.append({"role": "user", "text": request.message})
    conversation_history.append({"role": "model", "text": state.final_response})
    if len(conversation_history) > 40:
        conversation_history = conversation_history[-40:]

    return ChatResponse(
        response=state.final_response or "I've processed your request.",
        agent="Agentic Pipeline",
        agent_trace=state.agent_trace,
        is_emergency=state.is_emergency,
        severity=state.severity,
        severity_level=state.severity_level,
        symptoms=state.symptoms,
        appointment=state.appointment,
        scheduled_lab_test=state.scheduled_lab_test,
        notification_message=state.notification_message,
        doctor_summary=state.doctor_summary if isinstance(state.doctor_summary, dict) else {},
        matched_topics=state.matched_topics,
        recovery_log=state.recovery_log,
        recovery_log_user=state.recovery_log_user,
        errors=state.errors,
        planner_tasks=state.planner_tasks,
        pipeline_summary=state.pipeline_summary,
        final_json=state.final_json,
    )


@app.post("/api/reset")
async def reset_chat():
    global conversation_history
    conversation_history = []
    return {"status": "ok"}


# ── Patient records ──────────────────────────────────────────────────

@app.get("/api/records")
async def get_records():
    return get_all_patients()


@app.post("/api/records")
async def create_record(patient: PatientRequest):
    add_patient(patient.name, patient.age, patient.medical_history, patient.allergies)
    return {"status": "success"}


# ── Appointments ─────────────────────────────────────────────────────

@app.get("/api/appointments")
async def get_appointments():
    return get_all_appointments()


@app.post("/api/appointments")
async def book_appointment(appointment: AppointmentRequest):
    schedule_appointment(
        appointment.patient_name, appointment.date_time, appointment.reason
    )
    return {"status": "success"}


# ── Doctors ──────────────────────────────────────────────────────────

@app.get("/api/doctors")
async def get_doctors():
    return get_all_doctors()


# ── Lab tests ────────────────────────────────────────────────────────

@app.get("/api/lab-tests")
async def get_lab_tests():
    return get_all_lab_tests()


# ── Notifications ────────────────────────────────────────────────────

@app.get("/api/notifications")
async def get_notifications():
    return get_all_notifications()


# ── Clinical knowledge ───────────────────────────────────────────────

@app.get("/api/knowledge")
async def get_knowledge():
    return get_knowledge_base()


# ── Entry point ──────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
