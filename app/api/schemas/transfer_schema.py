from pydantic import BaseModel


class TransferSchema(

    BaseModel
):

    donor_branch: str

    receiver_branch: str

    barcode: str

    size: str

    quantity: int

    priority: str