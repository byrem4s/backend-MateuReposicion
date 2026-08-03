from copy import copy
from collections import OrderedDict, defaultdict

from app.models.transfer_model import (
    TransferSuggestion
)

from app.core.product_rules import (
    build_transfer_reason_by_family,
    calculate_donor_reserve,
    copy_product_metadata,
    is_deposito_branch,
    is_outlet_candidate,
    make_branch_product_variant_key,
    make_product_variant_key,
    normalize_text
)

from app.core.branch_rules import (
    can_transfer_between_branches,
    find_best_outlet_destination,
    is_branch_outlet
)


def build_transfer_suggestions(
    decisions,
    stock_items,
    deposito_items
):

    transfer_list = []

    available_branches = build_available_branches(
        stock_items=stock_items,
        deposito_items=deposito_items
    )

    stock_map = build_stock_map(
        stock_items
    )

    deposito_map = build_deposito_map(
        deposito_items
    )

    demand_branch_keys = build_demand_branch_keys(
        decisions
    )

    destination_existing_keys = build_destination_existing_keys(
        stock_items=stock_items,
        decisions=decisions
    )

    for decision in decisions:

        needed = decision.residual_need

        if is_outlet_candidate(
            decision
        ):

            outlet_branch = find_best_outlet_destination(
                product=decision,
                available_branches=available_branches
            )

            if outlet_branch:

                outlet_transfers = build_outlet_transfers_for_decision(
                    decision=decision,
                    stock_items=stock_items,
                    outlet_branch=outlet_branch
                )

                transfer_list.extend(
                    outlet_transfers
                )

            continue

        if needed <= 0:
            continue

        key = make_product_variant_key(
            decision
        )

        possible_donors = stock_map.get(
            key,
            []
        )

        possible_donors.sort(
            key=lambda item: item.stock,
            reverse=True
        )

        for donor in possible_donors:

            if needed <= 0:
                break

            if is_deposito_branch(
                donor.branch
            ):
                continue

            if donor.branch == decision.branch:
                continue

            product_exists_in_destination = destination_has_product(
                destination_existing_keys=destination_existing_keys,
                destination=decision.branch,
                product=decision
            )

            if not can_transfer_between_branches(
                origin=donor.branch,
                destination=decision.branch,
                product=decision,
                product_exists_in_destination=product_exists_in_destination,
                is_outlet_candidate=False
            ):
                continue

            donor_branch_key = make_branch_product_variant_key(
                donor
            )

            donor_has_recent_demand = donor_branch_key in demand_branch_keys

            reserve = calculate_donor_reserve(
                donor=donor,
                donor_has_recent_demand=donor_has_recent_demand
            )

            if donor.stock <= reserve:
                continue

            transferable = min(
                donor.stock - reserve,
                needed
            )

            if transferable <= 0:
                continue

            transfer = TransferSuggestion(
                origin=donor.branch,
                destination=decision.branch,
                barcode=decision.product_code,
                size=decision.size,
                quantity=transferable,
                priority=decision.risk.final_priority,
                reason=build_transfer_reason_by_family(
                    donor
                )
            )

            transfer = copy_product_metadata(
                transfer,
                decision
            )

            transfer_list.append(
                transfer
            )

            needed -= transferable
            donor.stock -= transferable

        if needed > 0:

            deposito = deposito_map.get(
                key
            )

            if deposito and deposito.stock > 0:

                product_exists_in_destination = destination_has_product(
                    destination_existing_keys=destination_existing_keys,
                    destination=decision.branch,
                    product=decision
                )

                if not can_transfer_between_branches(
                    origin=deposito.branch,
                    destination=decision.branch,
                    product=decision,
                    product_exists_in_destination=product_exists_in_destination,
                    is_outlet_candidate=False
                ):
                    continue

                transfer_quantity = min(
                    deposito.stock,
                    needed
                )

                transfer = TransferSuggestion(
                    origin=deposito.branch,
                    destination=decision.branch,
                    barcode=decision.product_code,
                    size=decision.size,
                    quantity=transfer_quantity,
                    priority=decision.risk.final_priority,
                    reason="Abastecimiento desde depósito"
                )

                transfer = copy_product_metadata(
                    transfer,
                    decision
                )

                transfer_list.append(
                    transfer
                )

                deposito.stock -= transfer_quantity

    return transfer_list


def build_stock_map(
    stock_items
):

    stock_map = {}

    for item in stock_items:

        key = make_product_variant_key(
            item
        )

        if key not in stock_map:
            stock_map[key] = []

        stock_map[key].append(
            item
        )

    return stock_map


def build_deposito_map(
    deposito_items
):

    deposito_map = {}

    for item in deposito_items:

        key = make_product_variant_key(
            item
        )

        if key not in deposito_map:

            deposito_map[key] = item

        else:

            deposito_map[key].stock += item.stock

    return deposito_map


def build_demand_branch_keys(
    decisions
):

    result = set()

    for decision in decisions:

        result.add(
            make_branch_product_variant_key(
                decision
            )
        )

    return result


def build_available_branches(
    stock_items,
    deposito_items
):

    branches = set()

    for item in stock_items or []:

        branch = getattr(
            item,
            "branch",
            None
        )

        if branch:
            branches.add(
                branch
            )

    for item in deposito_items or []:

        branch = getattr(
            item,
            "branch",
            None
        )

        if branch:
            branches.add(
                branch
            )

    return list(
        branches
    )


def build_destination_existing_keys(
    stock_items,
    decisions
):

    result = set()

    for item in stock_items or []:

        result.add(
            make_branch_product_variant_key(
                item
            )
        )

    for decision in decisions or []:

        result.add(
            make_branch_product_variant_key(
                decision
            )
        )

    return result


def destination_has_product(
    destination_existing_keys,
    destination,
    product
):

    original_branch = getattr(
        product,
        "branch",
        None
    )

    try:
        product.branch = destination

        key = make_branch_product_variant_key(
            product
        )

        return key in destination_existing_keys

    finally:

        try:
            product.branch = original_branch

        except Exception:
            pass


def build_outlet_transfers_for_decision(
    decision,
    stock_items,
    outlet_branch
):

    transfers = []

    key = make_product_variant_key(
        decision
    )

    for donor in stock_items:

        donor_key = make_product_variant_key(
            donor
        )

        if donor_key != key:
            continue

        if donor.branch == outlet_branch:
            continue

        if is_deposito_branch(
            donor.branch
        ):
            continue

        if is_branch_outlet(
            donor.branch
        ):
            continue

        if donor.stock <= 0:
            continue

        if not can_transfer_between_branches(
            origin=donor.branch,
            destination=outlet_branch,
            product=decision,
            product_exists_in_destination=True,
            is_outlet_candidate=True
        ):
            continue

        transfer = TransferSuggestion(
            origin=donor.branch,
            destination=outlet_branch,
            barcode=decision.product_code,
            size=decision.size,
            quantity=donor.stock,
            priority="BAJO",
            reason="Producto candidato a outlet por bajo stock total empresa"
        )

        transfer = copy_product_metadata(
            transfer,
            decision
        )

        transfers.append(
            transfer
        )

        donor.stock = 0

    return transfers


def normalize_transfer_suggestions(
    transfers,
    stock_items,
    deposito_items
):
    """Devuelve transferencias válidas, consolidadas y limitadas por stock físico.

    Esta es la última frontera antes de construir el F8. Evita cantidades
    negativas, orígenes/destinos vacíos, movimientos hacia la misma sucursal,
    filas duplicadas y compromisos superiores al stock real del origen.
    """

    source_capacity = defaultdict(int)

    for item in list(stock_items or []) + list(deposito_items or []):

        key = source_stock_key_from_item(
            item
        )

        source_capacity[key] += safe_int(
            getattr(
                item,
                "stock",
                0
            )
        )

    committed_by_source = defaultdict(int)
    grouped = OrderedDict()

    for transfer in transfers or []:

        origin = clean_text(
            getattr(
                transfer,
                "origin",
                ""
            )
        )

        destination = clean_text(
            getattr(
                transfer,
                "destination",
                ""
            )
        )

        code = clean_text(
            getattr(
                transfer,
                "barcode",
                ""
            )
        )

        size = clean_text(
            getattr(
                transfer,
                "size",
                ""
            )
        )

        requested = safe_int(
            getattr(
                transfer,
                "quantity",
                0
            )
        )

        if not origin or not destination or not code or not size:
            continue

        if requested <= 0:
            continue

        if normalize_transfer_key(origin) == normalize_transfer_key(destination):
            continue

        source_key = (
            normalize_transfer_key(origin),
            normalize_transfer_key(code),
            normalize_transfer_key(size)
        )

        physical_stock = source_capacity.get(
            source_key,
            0
        )

        available = max(
            physical_stock - committed_by_source[source_key],
            0
        )

        quantity = min(
            requested,
            available
        )

        if quantity <= 0:
            continue

        group_key = (
            normalize_transfer_key(origin),
            normalize_transfer_key(destination),
            normalize_transfer_key(code),
            normalize_transfer_key(size)
        )

        if group_key not in grouped:

            normalized = copy(
                transfer
            )

            normalized.origin = origin
            normalized.destination = destination
            normalized.barcode = code
            normalized.size = size
            normalized.quantity = 0

            grouped[group_key] = normalized

        grouped[group_key].quantity += quantity
        committed_by_source[source_key] += quantity

    return list(
        grouped.values()
    )


def apply_transfer_results_to_decisions(
    decisions,
    transfers
):
    """Actualiza cada decisión con lo que realmente quedó incluido en el F8."""

    transfer_map = defaultdict(int)

    for transfer in transfers or []:

        key = (
            normalize_transfer_key(
                getattr(
                    transfer,
                    "destination",
                    ""
                )
            ),
            normalize_transfer_key(
                getattr(
                    transfer,
                    "barcode",
                    ""
                )
            ),
            normalize_transfer_key(
                getattr(
                    transfer,
                    "size",
                    ""
                )
            )
        )

        transfer_map[key] += safe_int(
            getattr(
                transfer,
                "quantity",
                0
            )
        )

    for decision in decisions or []:

        key = (
            normalize_transfer_key(
                getattr(
                    decision,
                    "branch",
                    ""
                )
            ),
            normalize_transfer_key(
                getattr(
                    decision,
                    "product_code",
                    ""
                )
            ),
            normalize_transfer_key(
                getattr(
                    decision,
                    "size",
                    ""
                )
            )
        )

        needed = safe_int(
            getattr(
                decision,
                "needed",
                0
            )
        )

        replenished = min(
            transfer_map.get(
                key,
                0
            ),
            needed
        )

        residual = max(
            needed - replenished,
            0
        )

        decision.replenished = replenished
        decision.residual_need = residual

        risk = getattr(
            decision,
            "risk",
            None
        )

        if risk is not None:

            risk.residual_need = residual

            if needed > 0:
                risk.replenishment_ratio = round(
                    replenished / needed,
                    4
                )

    return decisions


def source_stock_key_from_item(
    item
):

    return (
        normalize_transfer_key(
            getattr(
                item,
                "branch",
                ""
            )
        ),
        normalize_transfer_key(
            getattr(
                item,
                "barcode",
                getattr(
                    item,
                    "product_code",
                    ""
                )
            )
        ),
        normalize_transfer_key(
            getattr(
                item,
                "size",
                ""
            )
        )
    )


def normalize_transfer_key(
    value
):

    normalized = normalize_text(
        value
    )

    compact = "".join(
        char
        for char in normalized
        if char.isalnum()
    )

    if compact in [
        "DEPOSITO",
        "DEPOSITOCENTRAL"
    ]:
        return "DEPOSITOCENTRAL"

    return compact


def clean_text(
    value
):

    return str(
        value or ""
    ).strip()


def safe_int(
    value
):

    try:
        return int(
            float(
                value or 0
            )
        )

    except (
        TypeError,
        ValueError
    ):
        return 0
