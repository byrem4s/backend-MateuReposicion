from collections import defaultdict
from dataclasses import dataclass


ALGORITHM_VERSION = "2.3.0"


@dataclass(frozen=True)
class AllocationRules:
    depot_first: bool = True
    depot_reserve: int = 0
    low_demand_daily_threshold: float = 0.5
    low_demand_branch_reserve: int = 1
    medium_high_demand_branch_reserve: int = 2
    reserve_demand_horizon_days: int = 3
    reserve_low_expected_units_threshold: float = 1.0
    anti_ping_pong_days: int = 7
    allocation_objective: str = "BALANCED"

    def __post_init__(self):
        if self.allocation_objective not in {"BALANCED", "PRIORITY", "LOGISTICS"}:
            raise ValueError("Objetivo de asignaciÃ³n invÃ¡lido")
        if not self.depot_first:
            raise ValueError("V2 requiere prioridad del depósito")
        if self.depot_reserve != 0:
            raise ValueError("El depósito debe poder vaciar su stock")
        if self.reserve_demand_horizon_days < 1:
            raise ValueError("El horizonte de reserva debe ser positivo")
        if self.reserve_low_expected_units_threshold < 0:
            raise ValueError("El umbral esperado de reserva no puede ser negativo")
        if not 0 <= self.anti_ping_pong_days <= 7:
            raise ValueError(
                "La ventana anti ping-pong debe estar entre 0 y 7 días"
            )


@dataclass(frozen=True)
class DemandNeed:
    branch: str
    sku: str
    size: str
    current_stock: int
    target_stock: int
    daily_demand_rate: float
    priority_score: float

    @property
    def needed(self) -> int:
        return max(self.target_stock - self.current_stock, 0)


@dataclass(frozen=True)
class SupplyPosition:
    branch: str
    sku: str
    size: str
    physical_stock: int
    reserved_stock: int = 0
    outbound_stock: int = 0
    daily_demand_rate: float = 0
    is_depot: bool = False
    reserve_horizon_days: float | None = None

    @property
    def operational_stock(self) -> int:
        return max(
            self.physical_stock
            - self.reserved_stock
            - self.outbound_stock,
            0,
        )


@dataclass(frozen=True)
class RecentTransfer:
    origin: str
    destination: str
    sku: str
    size: str
    age_days: int
    block_days: int | None = None


@dataclass(frozen=True)
class TransferRecommendation:
    origin: str
    destination: str
    sku: str
    size: str
    quantity: int
    needed_quantity: int
    fulfillment_status: str
    priority_score: float
    donor_reserve: int
    source_stock_after: int
    reason: str


@dataclass(frozen=True)
class NeedResult:
    branch: str
    sku: str
    size: str
    needed_quantity: int
    allocated_quantity: int
    residual_quantity: int
    fulfillment_status: str


@dataclass(frozen=True)
class OptimizationResult:
    algorithm_version: str
    recommendations: tuple[TransferRecommendation, ...]
    needs: tuple[NeedResult, ...]


def optimize_replenishment(
    *,
    needs: list[DemandNeed],
    supplies: list[SupplyPosition],
    rules: AllocationRules,
    recent_transfers: list[RecentTransfer] | None = None,
) -> OptimizationResult:
    _validate_unique_needs(needs)
    _validate_non_negative(needs, supplies)
    recent_transfers = recent_transfers or []

    active_needs = [need for need in needs if need.needed > 0]
    need_by_id = {
        _need_id(need): need
        for need in active_needs
    }
    residual = {
        need_id: need.needed
        for need_id, need in need_by_id.items()
    }
    allocations: dict[
        tuple[str, str, str, str],
        int,
    ] = defaultdict(int)
    source_metadata: dict[
        tuple[str, str, str],
        dict,
    ] = {}

    product_keys = sorted(
        {
            (need.sku, need.size)
            for need in active_needs
        }
    )
    for sku, size in product_keys:
        product_needs = sorted(
            (
                need
                for need in active_needs
                if (need.sku, need.size) == (sku, size)
            ),
            key=_need_priority_key,
        )
        product_supplies = [
            supply
            for supply in supplies
            if (supply.sku, supply.size) == (sku, size)
        ]
        depot_sources = sorted(
            (source for source in product_supplies if source.is_depot),
            key=lambda source: source.branch,
        )
        branch_sources = sorted(
            (
                source
                for source in product_supplies
                if not source.is_depot
            ),
            key=lambda source: (
                -_transferable_stock(source, rules),
                source.branch,
            ),
        )
        sources = depot_sources + branch_sources

        for source in sources:
            available = _transferable_stock(source, rules)
            if available <= 0:
                continue
            donor_reserve = _donor_reserve(source, rules)
            eligible_needs = [
                need
                for need in product_needs
                if need.branch != source.branch
                and residual[_need_id(need)] > 0
                and not _is_reverse_transfer_blocked(
                    source=source,
                    need=need,
                    recent_transfers=recent_transfers,
                    block_days=rules.anti_ping_pong_days,
                )
            ]
            while available > 0 and eligible_needs:
                progressed = False
                allocation_order = eligible_needs
                if rules.allocation_objective in {"PRIORITY", "LOGISTICS"}:
                    allocation_order = eligible_needs[:1]
                for need in allocation_order:
                    need_id = _need_id(need)
                    if residual[need_id] <= 0:
                        continue
                    allocation_key = (
                        source.branch,
                        need.branch,
                        sku,
                        size,
                    )
                    allocations[allocation_key] += 1
                    residual[need_id] -= 1
                    available -= 1
                    progressed = True
                    if available <= 0:
                        break
                if not progressed:
                    break
                eligible_needs = [
                    need
                    for need in eligible_needs
                    if residual[_need_id(need)] > 0
                ]
            source_metadata[(source.branch, sku, size)] = {
                "reserve": donor_reserve,
                "stock_after": source.operational_stock
                - sum(
                    quantity
                    for (
                        origin,
                        _,
                        allocated_sku,
                        allocated_size,
                    ), quantity in allocations.items()
                    if origin == source.branch
                    and allocated_sku == sku
                    and allocated_size == size
                ),
                "is_depot": source.is_depot,
            }

    allocated_by_need: dict[tuple[str, str, str], int] = defaultdict(int)
    for (_, destination, sku, size), quantity in allocations.items():
        allocated_by_need[(destination, sku, size)] += quantity

    need_results: list[NeedResult] = []
    for need in sorted(active_needs, key=_need_priority_key):
        need_id = _need_id(need)
        allocated = allocated_by_need[need_id]
        need_results.append(
            NeedResult(
                branch=need.branch,
                sku=need.sku,
                size=need.size,
                needed_quantity=need.needed,
                allocated_quantity=allocated,
                residual_quantity=need.needed - allocated,
                fulfillment_status=_fulfillment_status(
                    allocated,
                    need.needed,
                ),
            )
        )

    recommendations: list[TransferRecommendation] = []
    for (
        origin,
        destination,
        sku,
        size,
    ), quantity in sorted(allocations.items()):
        need = need_by_id[(destination, sku, size)]
        total_allocated = allocated_by_need[(destination, sku, size)]
        metadata = source_metadata[(origin, sku, size)]
        recommendations.append(
            TransferRecommendation(
                origin=origin,
                destination=destination,
                sku=sku,
                size=size,
                quantity=quantity,
                needed_quantity=need.needed,
                fulfillment_status=_fulfillment_status(
                    total_allocated,
                    need.needed,
                ),
                priority_score=need.priority_score,
                donor_reserve=metadata["reserve"],
                source_stock_after=metadata["stock_after"],
                reason=_build_reason(
                    is_depot=metadata["is_depot"],
                    quantity=quantity,
                    need=need,
                    fulfillment_status=_fulfillment_status(
                        total_allocated,
                        need.needed,
                    ),
                    reserve=metadata["reserve"],
                ),
            )
        )

    return OptimizationResult(
        algorithm_version=ALGORITHM_VERSION,
        recommendations=tuple(recommendations),
        needs=tuple(need_results),
    )


def _transferable_stock(
    source: SupplyPosition,
    rules: AllocationRules,
) -> int:
    return max(
        source.operational_stock - _donor_reserve(source, rules),
        0,
    )


def _donor_reserve(
    source: SupplyPosition,
    rules: AllocationRules,
) -> int:
    if source.is_depot:
        return rules.depot_reserve
    expected_units = (
        source.daily_demand_rate
        * (
            source.reserve_horizon_days
            if source.reserve_horizon_days is not None
            else rules.reserve_demand_horizon_days
        )
    )
    if (
        source.daily_demand_rate < rules.low_demand_daily_threshold
        and expected_units <= rules.reserve_low_expected_units_threshold
    ):
        return rules.low_demand_branch_reserve
    return rules.medium_high_demand_branch_reserve


def _is_reverse_transfer_blocked(
    *,
    source: SupplyPosition,
    need: DemandNeed,
    recent_transfers: list[RecentTransfer],
    block_days: int,
) -> bool:
    return any(
        transfer.sku == need.sku
        and transfer.size == need.size
        and transfer.origin == need.branch
        and transfer.destination == source.branch
        and transfer.age_days
        < min(
            max(
                transfer.block_days
                if transfer.block_days is not None
                else block_days,
                0,
            ),
            7,
        )
        for transfer in recent_transfers
    )


def _need_id(need: DemandNeed) -> tuple[str, str, str]:
    return need.branch, need.sku, need.size


def _need_priority_key(need: DemandNeed) -> tuple:
    return (
        -need.priority_score,
        -need.daily_demand_rate,
        -need.needed,
        need.branch,
        need.sku,
        need.size,
    )


def _fulfillment_status(allocated: int, needed: int) -> str:
    if allocated >= needed and needed > 0:
        return "COMPLETE"
    if allocated > 0:
        return "PARTIAL"
    return "UNFILLED"


def _build_reason(
    *,
    is_depot: bool,
    quantity: int,
    need: DemandNeed,
    fulfillment_status: str,
    reserve: int,
) -> str:
    source = "depósito prioritario" if is_depot else "sucursal donante"
    coverage = {
        "COMPLETE": "cubre toda la necesidad",
        "PARTIAL": "cubre parcialmente la necesidad",
        "UNFILLED": "no cubre la necesidad",
    }[fulfillment_status]
    return (
        f"{quantity} unidad(es) desde {source}; {coverage}. "
        f"Demanda diaria del destino: {need.daily_demand_rate:.2f}. "
        f"Reserva del origen: {reserve}."
    )


def _validate_unique_needs(needs: list[DemandNeed]) -> None:
    identifiers = [_need_id(need) for need in needs]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError(
            "Solo puede existir una necesidad por sucursal, SKU y talle"
        )


def _validate_non_negative(
    needs: list[DemandNeed],
    supplies: list[SupplyPosition],
) -> None:
    for need in needs:
        if (
            need.current_stock < 0
            or need.target_stock < 0
            or need.daily_demand_rate < 0
        ):
            raise ValueError("Las necesidades no admiten valores negativos")
    for source in supplies:
        if (
            source.physical_stock < 0
            or source.reserved_stock < 0
            or source.outbound_stock < 0
            or source.daily_demand_rate < 0
        ):
            raise ValueError("El stock no admite valores negativos")
