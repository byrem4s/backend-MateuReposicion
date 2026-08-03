from pydantic import BaseModel
from typing import Any


class ApiResponse(

    BaseModel
):

    status: str

    data: Any = None

    message: str | None = None