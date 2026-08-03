# Agrega riesgo operacional a cada decisión.
from dataclasses import dataclass

from app.models.replenishment_risk import (
    ReplenishmentRisk
)


@dataclass
class ReplenishmentDecision:

    branch: str

    product_code: str

    size: str

    current_stock: int

    units_sold: int

    needed: int

    replenished: int

    residual_need: int

    risk: ReplenishmentRisk