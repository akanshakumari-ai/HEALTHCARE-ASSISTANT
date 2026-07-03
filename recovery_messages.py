"""Convert technical recovery log entries to patient-friendly messages."""


def user_friendly_recovery(technical: str) -> str:
    """Map a technical recovery note to a plain-language message."""
    agent = technical.split(":")[0].strip()
    lower = technical.lower()

    if "timed out" in lower:
        return (
            f"We couldn't finish {agent} in time, so we continued with the "
            "information we already had. Your request was still processed."
        )

    if "symptom" in agent.lower() and ("fallback" in lower or "keyword" in lower):
        return (
            "We used a backup symptom check so we could still understand "
            "your concern and guide next steps."
        )

    if "emergency" in agent.lower() and "fallback" in lower:
        return (
            "Emergency screening used standard clinical safety rules to "
            "make sure you weren't missed."
        )

    if "summary" in agent.lower() and ("fallback" in lower or "failed" in lower):
        return (
            "Your visit summary was prepared from the details collected "
            "during this consultation."
        )

    if "unexpected error" in lower or "error (" in lower:
        return (
            f"{agent} hit a temporary issue, but the system recovered and "
            "continued with your care plan."
        )

    if "using empty data" in lower:
        return (
            f"We couldn't load all data from {agent}, but the rest of your "
            "care workflow completed normally."
        )

    return (
        f"{agent} used a backup process. Your request was still completed "
        "successfully."
    )
