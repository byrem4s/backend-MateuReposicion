from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Generic, Protocol, TypeVar


@dataclass(frozen=True)
class SourceProduct:
    external_id: str
    sku: str
    size: str
    description: str | None = None
    brand: str | None = None
    category: str | None = None
    gender: str | None = None
    size_system: str | None = None
    discipline: str | None = None
    group_1: str | None = None
    group_2: str | None = None


@dataclass(frozen=True)
class SourceInventory:
    branch_external_id: str
    product_external_id: str
    physical_stock: int
    observed_at: datetime


@dataclass(frozen=True)
class SourceSale:
    branch_external_id: str
    product_external_id: str
    sale_date: date
    units: int
    had_stock: bool | None = None


RecordT = TypeVar("RecordT")


@dataclass(frozen=True)
class SourcePage(Generic[RecordT]):
    records: tuple[RecordT, ...]
    next_cursor: str | None
    source_updated_at: datetime


class RetailReadAdapter(Protocol):
    """Contrato de solo lectura que deberá implementar el conector con TS."""

    source_name: str

    def health_check(self) -> bool: ...

    def read_products(
        self,
        *,
        cursor: str | None = None,
    ) -> SourcePage[SourceProduct]: ...

    def read_inventory(
        self,
        *,
        cursor: str | None = None,
    ) -> SourcePage[SourceInventory]: ...

    def read_sales(
        self,
        *,
        date_from: date,
        date_to: date,
        cursor: str | None = None,
    ) -> SourcePage[SourceSale]: ...
