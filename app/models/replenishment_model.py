from dataclasses import dataclass


@dataclass
class ReplenishmentDecision:

    branch: str

    barcode: str
    size: str

    current_stock: int
    sales: int

    needed: int
    suggested: int

    priority: str
    reason: str