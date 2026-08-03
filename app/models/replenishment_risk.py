# Agrega cobertura operacional explícita.
from dataclasses import dataclass


@dataclass
class ReplenishmentRisk:

    pre_risk_score: float

    post_risk_score: float

    velocity_score: float

    coverage_score: float

    coverage_days: float
    
    replenishment_ratio: float

    residual_need: int

    final_priority: str
