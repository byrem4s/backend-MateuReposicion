from dataclasses import dataclass


@dataclass
class TransferSuggestion:

    origin: str
    destination: str

    barcode: str
    size: str

    quantity: int

    priority: str
    reason: str