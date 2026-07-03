import asyncio
from .base import BaseAgent
from shared_state import SharedState
import database as db

# Maps symptom category to preferred doctor specialties (ordered by preference)
_SPECIALTY_MAP = {
    "Cardiology":        ["Cardiology", "Emergency Medicine", "General Medicine"],
    "Neurology":         ["Neurology", "General Medicine"],
    "Pulmonology":       ["Pulmonology", "Emergency Medicine", "General Medicine"],
    "Gastroenterology":  ["Gastroenterology", "General Medicine"],
    "Endocrinology":     ["Endocrinology", "General Medicine"],
    "Orthopedics":       ["Orthopedics", "General Medicine"],
    "Emergency Medicine":["Emergency Medicine", "Cardiology", "General Medicine"],
    "General Medicine":  ["General Medicine"],
}


class DoctorSearchAgent(BaseAgent):
    async def run(self, state: SharedState) -> SharedState:
        state.agent_trace.append("Doctor Search")
        try:
            loop = asyncio.get_event_loop()
            all_doctors = await loop.run_in_executor(None, db.get_all_doctors)

            target_specialties = _SPECIALTY_MAP.get(
                state.symptom_category, ["General Medicine"]
            )

            matches = [d for d in all_doctors if d["specialty"] in target_specialties]

            # Sort by specialty preference rank
            def rank(doc):
                try:
                    return target_specialties.index(doc["specialty"])
                except ValueError:
                    return 99

            state.matching_doctors = sorted(matches, key=rank)
        except Exception as exc:
            state.errors["DoctorSearchAgent"] = str(exc)
        return state
