from pydantic import BaseModel


class PipelineStatusSchema(

    BaseModel
):

    pipeline_ready: bool

    stock_available: bool

    deposito_available: bool

    sales_available: bool

    fresh_sales_files: int

    total_sales_files: int