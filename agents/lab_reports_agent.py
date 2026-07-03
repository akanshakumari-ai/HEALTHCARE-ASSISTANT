import asyncio
from .base import BaseAgent
from shared_state import SharedState
import database as db


class LabReportsAgent(BaseAgent):
    async def run(self, state: SharedState) -> SharedState:
        state.agent_trace.append("Lab Reports")
        try:
            loop = asyncio.get_event_loop()
            reports = await loop.run_in_executor(
                None, db.get_patient_lab_reports, state.patient_name
            )
            state.lab_reports = reports or []
        except Exception as exc:
            state.errors["LabReportsAgent"] = str(exc)
        return state
