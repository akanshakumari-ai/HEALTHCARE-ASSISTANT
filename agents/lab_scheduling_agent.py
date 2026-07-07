import asyncio
from datetime import datetime, timedelta
from .base import BaseAgent
from shared_state import SharedState
import database as db


class LabSchedulingAgent(BaseAgent):
    async def run(self, state: SharedState) -> SharedState:
        state.agent_trace.append("Lab Scheduling")
        try:
            # Determine which test is needed
            if state.ecg_needed:
                # Check if ECG already exists
                has_ecg = any("ecg" in r.get("test_name", "").lower() for r in state.lab_reports)
                if has_ecg:
                    state.agent_trace[-1] += " [skipped: ECG already exists]"
                    return state
                test_name = "12-Lead ECG"
            else:
                test_name = "Complete Blood Panel"

            # Emergency: schedule within 1 hour; otherwise tomorrow at 09:00
            now = datetime.now()
            if state.is_emergency:
                scheduled_dt = now + timedelta(hours=1)
            else:
                scheduled_dt = (now + timedelta(days=1)).replace(
                    hour=9, minute=0, second=0, microsecond=0
                )
            scheduled_str = scheduled_dt.strftime("%Y-%m-%d %H:%M")

            loop = asyncio.get_event_loop()
            test_id = await loop.run_in_executor(
                None, db.schedule_lab_test, state.patient_id, test_name, scheduled_str
            )

            state.scheduled_lab_test = {
                "id": test_id,
                "test_name": test_name,
                "scheduled_date": scheduled_str,
                "status": "Pending",
                "urgent": state.is_emergency,
            }
        except Exception as exc:
            state.errors["LabSchedulingAgent"] = str(exc)
        return state
