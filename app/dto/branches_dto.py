from typing import List

from pydantic import BaseModel


class BranchesSummaryDTO(BaseModel):

    branches: int
    average_health: int
    high_risk: int
    movements: int


class BranchIssuesDTO(BaseModel):

    break_risk: int
    no_rotation: int
    overstock: int
    incomplete_curve: int


class BranchRiskProductDTO(BaseModel):

    id: str
    name: str
    status: str
    stock: int
    needed: int
    priority: str


class BranchRankingDTO(BaseModel):

    id: str
    branch: str
    subtitle: str
    health: int
    risk_level: str

    issues: BranchIssuesDTO
    total_cases: int


class BranchDetailDTO(BaseModel):

    id: str
    branch: str
    subtitle: str
    health: int
    risk_level: str

    issues: BranchIssuesDTO
    total_cases: int

    risk_products: List[BranchRiskProductDTO]


class BranchesResponseDTO(BaseModel):

    summary: BranchesSummaryDTO
    ranking: List[BranchRankingDTO]