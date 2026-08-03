from dataclasses import dataclass, field
from typing import Dict, Any


@dataclass
class StockItem:

    branch: str
    category: str

    barcode: str
    size: str

    stock: int

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )