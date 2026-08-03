from pydantic import BaseModel


class TransferDTO(BaseModel):

    origin: str
    destination: str

    barcode: str
    size: str

    quantity: int

    priority: str
    reason: str