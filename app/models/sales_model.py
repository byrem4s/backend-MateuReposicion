from dataclasses import dataclass, field
from typing import Dict, Any, List


@dataclass
class SalesItem:

    branch: str
    category: str

    barcode: str
    size: str

    units_sold: int

    daily_sales: List[int]

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )