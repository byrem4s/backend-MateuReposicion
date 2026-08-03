from pydantic import BaseModel


class PipelineExecutionSchema(

    BaseModel
):

    executed: bool

    message: str