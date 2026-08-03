from pydantic import BaseModel


class HomeSummarySchema(

    BaseModel
):

    total_branches: int

    critical_alerts: int

    transfers_needed: int

    operational_health: float