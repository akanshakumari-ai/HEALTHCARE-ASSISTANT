import asyncio
import json
from datetime import datetime, timedelta
from .base import BaseAgent
from shared_state import SharedState
import database as db


class AppointmentAgent(BaseAgent):
    async def run(self, state: SharedState) -> SharedState:
        state.agent_trace.append("Appointment Booking")

        # Skip booking if there are no symptoms and it's not an emergency
        if not state.symptoms and not state.is_emergency:
            return state

        try:
            doctor = self._select_doctor(state)
            if not doctor:
                return state

            slot = self._pick_slot(doctor, state.is_emergency)
            reason_parts = state.symptoms[:2] if state.symptoms else [state.user_message[:60]]
            reason = (
                "EMERGENCY - " + ", ".join(reason_parts)
                if state.is_emergency
                else ", ".join(reason_parts)
            )

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                db.schedule_appointment,
                state.patient_name,
                slot,
                reason,
                doctor["name"],
                doctor["specialty"],
            )

            state.appointment = {
                "doctor_name": doctor["name"],
                "doctor_specialty": doctor["specialty"],
                "doctor_contact": doctor.get("contact", ""),
                "date_time": slot,
                "reason": reason,
                "is_emergency": state.is_emergency,
            }
        except Exception as exc:
            state.errors["AppointmentAgent"] = str(exc)
        return state

    def _select_doctor(self, state: SharedState):
        if not state.matching_doctors:
            return None
        # Emergency: prefer Emergency Medicine specialist
        if state.is_emergency:
            for doc in state.matching_doctors:
                if doc["specialty"] == "Emergency Medicine":
                    return doc
        # ECG needed: prefer Cardiology
        if state.ecg_needed:
            for doc in state.matching_doctors:
                if doc["specialty"] == "Cardiology":
                    return doc
        return state.matching_doctors[0]

    def _pick_slot(self, doctor: dict, is_emergency: bool) -> str:
        try:
            slots = json.loads(doctor.get("available_slots", "[]"))
            if not slots:
                # Fallback: next business day 09:00
                return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d 09:00")
            if is_emergency:
                return slots[0]
            now = datetime.now()
            future = [s for s in slots if datetime.fromisoformat(s) > now]
            return future[0] if future else slots[-1]
        except Exception:
            return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d 09:00")
