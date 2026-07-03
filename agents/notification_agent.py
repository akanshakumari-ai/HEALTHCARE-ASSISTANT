import asyncio
from datetime import datetime
from .base import BaseAgent
from shared_state import SharedState
import database as db


class NotificationAgent(BaseAgent):
    async def run(self, state: SharedState) -> SharedState:
        state.agent_trace.append("Notification")
        try:
            lines = [f"Dear {state.patient_name},\n"]

            if state.is_emergency:
                lines.append(
                    "!! URGENT ALERT: Based on your reported symptoms, "
                    "you should seek immediate medical attention. "
                    "Please call emergency services (911) or go to the nearest Emergency Room now."
                )

            if state.appointment:
                apt = state.appointment
                urgency_label = "URGENT " if apt.get("is_emergency") else ""
                lines.append(
                    f"\n{urgency_label}Appointment Scheduled:\n"
                    f"  Doctor  : {apt['doctor_name']} ({apt['doctor_specialty']})\n"
                    f"  Date    : {apt['date_time']}\n"
                    f"  Reason  : {apt['reason']}\n"
                    f"  Contact : {apt.get('doctor_contact', 'See front desk')}"
                )

            if state.scheduled_lab_test:
                lab = state.scheduled_lab_test
                urgent_label = "URGENT " if lab.get("urgent") else ""
                lines.append(
                    f"\n{urgent_label}Lab Test Scheduled:\n"
                    f"  Test    : {lab['test_name']}\n"
                    f"  Date    : {lab['scheduled_date']}\n"
                    f"  Status  : {lab['status']}"
                )

            lines.append(
                "\nPlease arrive 10 minutes early and bring a valid photo ID and your insurance card."
            )
            lines.append("\n— Aura Health System")

            message = "\n".join(lines)
            state.notification_message = message

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                db.add_notification,
                state.patient_name,
                message,
                datetime.now().isoformat(),
                "app",
            )
            state.notification_sent = True
        except Exception as exc:
            state.errors["NotificationAgent"] = str(exc)
        return state
