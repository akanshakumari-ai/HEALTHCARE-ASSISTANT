import asyncio
from .base import BaseAgent
from shared_state import SharedState
import database as db


class PatientRecordsAgent(BaseAgent):
    async def run(self, state: SharedState) -> SharedState:
        state.agent_trace.append("Patient Records")
        try:
            loop = asyncio.get_event_loop()
            patient = await loop.run_in_executor(
                None, db.get_patient_history, state.patient_id
            )
            if patient:
                state.patient_history = patient
                state.patient_name = patient.get("name", state.patient_name)
            else:
                state.patient_history = {}
        except Exception as exc:
            state.errors["PatientRecordsAgent"] = str(exc)
        return state
