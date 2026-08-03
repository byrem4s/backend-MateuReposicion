from pydantic import BaseModel


class ErrorSchema(

    BaseModel
):

    status: str = "ERROR"

    code: str

    message: str