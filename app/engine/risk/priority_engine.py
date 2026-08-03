# Transforma scores numéricos en prioridad operacional.
def calculate_priority(
    risk_score: float
) -> str:

    if risk_score >= 0.85:
        return "CRITICAL"

    if risk_score >= 0.65:
        return "HIGH"

    if risk_score >= 0.40:
        return "MEDIUM"

    return "LOW"