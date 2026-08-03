from typing import List

from fastapi import APIRouter

from app.dto.transfer_dto import (
    TransferDTO
)

from app.services.analytics_service import (
    get_transfers_data
)

router = APIRouter(
    prefix="/transfers",
    tags=["Transfers"]
)


@router.get(
    "/",
    response_model=List[TransferDTO]
)
def get_transfers():

    data = get_transfers_data()

    return [
        TransferDTO(**item.__dict__)
        for item in data
    ]