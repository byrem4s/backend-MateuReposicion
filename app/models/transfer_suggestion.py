# Representa una transferencia operacional.
from dataclasses import dataclass


@dataclass
class TransferSuggestion:

    donor_branch: str

    receiver_branch: str

    product_code: str

    size: str

    quantity: int

    donor_coverage_days: float

    receiver_priority: str