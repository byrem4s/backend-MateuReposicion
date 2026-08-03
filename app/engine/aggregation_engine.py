from collections import defaultdict
from copy import copy

from app.core.product_rules import (
    calculate_donor_reserve,
    format_size_for_display,
    is_deposito_branch,
    normalize_text as normalize_product_text
)

from app.core.branch_rules import (
    can_transfer_between_branches,
    is_branch_outlet
)

def calculate_priority(item):

    risk = getattr(
        item,
        "risk",
        None
    )

    final_priority = getattr(
        risk,
        "final_priority",
        None
    )

    if final_priority in [
        "CRITICAL",
        "HIGH",
        "MEDIUM"
    ]:
        return final_priority

    needed = int(
        getattr(
            item,
            "needed",
            0
        ) or 0
    )

    if needed >= 15:
        return "CRITICAL"

    if needed >= 8:
        return "HIGH"

    return "MEDIUM"


def build_home_summary(
    decisions,
    transfers,
    last_update=None
):

    cases = build_replenishment_cases(
        decisions=decisions,
        transfers=transfers
    )

    return build_home_summary_from_cases(
        cases=cases,
        last_update=last_update
    )


def build_home_summary_from_cases(
    cases,
    last_update=None
):

    completed_replenishments = 0
    partial_replenishments = 0
    without_replenishment = 0

    movements = 0
    suggested_units = 0
    covered_units = 0
    pending_units = 0

    risky_branches = set()

    risks = {
        "critical": 0,
        "high": 0,
        "medium": 0
    }

    for case in cases or []:

        needed = safe_int_value(
            case.get("needed")
        )

        replenished = min(
            safe_int_value(
                case.get("replenished")
            ),
            needed
        )

        residual = max(
            needed - replenished,
            0
        )

        movements += replenished
        suggested_units += needed
        covered_units += replenished
        pending_units += residual

        if residual <= 0:
            completed_replenishments += 1

        elif replenished > 0:
            partial_replenishments += 1

        else:
            without_replenishment += 1

        if residual > 0:

            priority = str(
                case.get(
                    "priority",
                    "MEDIUM"
                )
            ).upper()

            priority_key = priority.lower()

            if priority_key not in risks:
                priority_key = "medium"

            risks[priority_key] += 1

            branch = str(
                case.get(
                    "branch",
                    ""
                )
            )

            if branch:
                risky_branches.add(branch)

    coverage_rate = calculate_coverage_rate(
        covered_units=covered_units,
        suggested_units=suggested_units
    )

    return {
        "summary": {
            "movements": movements,
            "completed_replenishments": completed_replenishments,
            "partial_replenishments": partial_replenishments,
            "without_replenishment": without_replenishment,
            "suggested_units": suggested_units,
            "covered_units": covered_units,
            "pending_units": pending_units,
            "coverage_rate": coverage_rate,
            "detected_cases": len(
                cases or []
            ),
            "branches_with_risk": len(
                risky_branches
            ),
            "last_update": format_last_update(
                last_update
            )
        },
        "risks": risks
    }


def calculate_coverage_rate(
    covered_units,
    suggested_units
):

    if suggested_units <= 0:

        return 0

    return int(
        round(
            covered_units / suggested_units * 100
        )
    )


def format_last_update(value):

    if value is None:

        return "-"

    if hasattr(
        value,
        "strftime"
    ):

        return value.strftime(
            "%H:%M"
        )

    return str(value)

def build_branch_health(decisions):

    branch_stats = defaultdict(list)

    for decision in decisions:

        branch_stats[
            decision.branch
        ].append(decision)

    branches = []

    for branch, items in branch_stats.items():

        critical = 0
        high = 0
        medium = 0

        for item in items:

            priority = calculate_priority(item)

            if priority == "CRITICAL":
                critical += 1

            elif priority == "HIGH":
                high += 1

            else:
                medium += 1

        total_risk = (
            critical * 3 +
            high * 2 +
            medium
        )

        health = max(
            100 - total_risk,
            0
        )

        branches.append({

            "branch": branch,

            "health": health,

            "critical": critical,

            "high": high,

            "medium": medium,

            "total_cases": len(items)
        })

    branches.sort(
        key=lambda x: x["health"],
        reverse=True
    )

    return branches

def build_branches_dashboard(
    decisions,
    transfers,
    stock_items,
    sales_items
):

    branch_stats = group_decisions_by_branch(
        decisions
    )

    sales_map = build_sales_map(
        sales_items
    )

    stock_by_branch = group_stock_by_branch(
        stock_items
    )

    ranking = []

    for branch, items in branch_stats.items():

        stock_for_branch = stock_by_branch.get(
            branch,
            []
        )

        issues = calculate_branch_issues(
            branch=branch,
            decisions=items,
            stock_items=stock_for_branch,
            sales_map=sales_map
        )

        health = calculate_branch_health_from_risk(
            items
        )

        ranking.append({

            "id": branch,

            "branch": branch,

            "subtitle": f"{len(items)} casos",

            "health": health,

            "risk_level": branch_risk_level(
                health
            ),

            "issues": issues,

            "total_cases": len(items)
        })

    ranking.sort(
        key=lambda item: item["health"],
        reverse=True
    )

    average_health = calculate_average_health(
        ranking
    )

    high_risk = sum(
        1
        for item in ranking
        if item["issues"]["break_risk"] > 0
        or item["issues"]["no_rotation"] > 0
    )

    movements = sum(
        int(
            getattr(
                transfer,
                "quantity",
                0
            ) or 0
        )
        for transfer in transfers
    )

    return {
        "summary": {
            "branches": len(ranking),
            "average_health": average_health,
            "high_risk": high_risk,
            "movements": movements
        },
        "ranking": ranking
    }


def build_branch_detail(
    branch_id,
    decisions,
    stock_items,
    sales_items
):

    normalized_branch_id = normalize_text(
        branch_id
    )

    branch_decisions = [
        item
        for item in decisions
        if normalize_text(
            getattr(
                item,
                "branch",
                "-"
            )
        ) == normalized_branch_id
    ]

    branch_stock = [
        item
        for item in stock_items
        if normalize_text(
            get_item_branch(item)
        ) == normalized_branch_id
    ]

    if not branch_decisions and not branch_stock:

        return None

    branch_name = (
        getattr(
            branch_decisions[0],
            "branch",
            None
        )
        if branch_decisions
        else get_item_branch(
            branch_stock[0]
        )
    )

    sales_map = build_sales_map(
        sales_items
    )

    issues = calculate_branch_issues(
        branch=branch_name,
        decisions=branch_decisions,
        stock_items=branch_stock,
        sales_map=sales_map
    )

    health = calculate_branch_health_from_risk(
        branch_decisions
    )

    return {
        "id": branch_name,
        "branch": branch_name,
        "subtitle": f"{len(branch_decisions)} casos",
        "health": health,
        "risk_level": branch_risk_level(
            health
        ),
        "issues": issues,
        "total_cases": len(branch_decisions),
        "risk_products": build_branch_risk_products(
            branch_decisions
        )
    }


def group_decisions_by_branch(
    decisions
):

    branch_stats = defaultdict(list)

    for decision in decisions:

        branch = getattr(
            decision,
            "branch",
            "-"
        )

        branch_stats[branch].append(
            decision
        )

    return branch_stats


def group_stock_by_branch(
    stock_items
):

    stock_by_branch = defaultdict(list)

    for item in stock_items:

        branch = get_item_branch(
            item
        )

        stock_by_branch[branch].append(
            item
        )

    return stock_by_branch


def build_sales_map(
    sales_items
):

    sales_map = defaultdict(int)

    for item in sales_items:

        key = (
            normalize_text(
                get_item_branch(item)
            ),
            normalize_text(
                get_item_product_code(item)
            ),
            normalize_text(
                get_item_size(item)
            )
        )

        sales_map[key] += int(
            getattr(
                item,
                "units_sold",
                0
            ) or 0
        )

    return sales_map


def calculate_branch_issues(
    branch,
    decisions,
    stock_items,
    sales_map
):

    break_risk = len(
        [
            item
            for item in decisions
            if int(
                getattr(
                    item,
                    "needed",
                    0
                ) or 0
            ) > 0
        ]
    )

    no_rotation = calculate_no_rotation(
        branch=branch,
        stock_items=stock_items,
        sales_map=sales_map
    )

    overstock = calculate_overstock(
        branch=branch,
        stock_items=stock_items,
        sales_map=sales_map
    )

    incomplete_curve = calculate_incomplete_curve(
        stock_items
    )

    return {
        "break_risk": break_risk,
        "no_rotation": no_rotation,
        "overstock": overstock,
        "incomplete_curve": incomplete_curve
    }


def calculate_no_rotation(
    branch,
    stock_items,
    sales_map
):

    count = 0

    for item in stock_items:

        stock = get_item_stock(
            item
        )

        if stock <= 0:

            continue

        sold = sales_map.get(
            (
                normalize_text(branch),
                normalize_text(
                    get_item_product_code(item)
                ),
                normalize_text(
                    get_item_size(item)
                )
            ),
            0
        )

        if sold <= 0:

            count += 1

    return count


def calculate_overstock(
    branch,
    stock_items,
    sales_map
):

    count = 0

    for item in stock_items:

        stock = get_item_stock(
            item
        )

        if stock < 10:

            continue

        sold = sales_map.get(
            (
                normalize_text(branch),
                normalize_text(
                    get_item_product_code(item)
                ),
                normalize_text(
                    get_item_size(item)
                )
            ),
            0
        )

        if sold <= 1:

            count += 1

    return count


def calculate_incomplete_curve(
    stock_items
):

    product_sizes = defaultdict(set)

    for item in stock_items:

        stock = get_item_stock(
            item
        )

        if stock <= 0:

            continue

        product_code = get_item_product_code(
            item
        )

        size = get_item_size(
            item
        )

        product_sizes[product_code].add(
            size
        )

    count = 0

    for sizes in product_sizes.values():

        if 0 < len(sizes) < 3:

            count += 1

    return count


def build_branch_risk_products(
    items
):

    products = []

    sorted_items = sorted(
        items,
        key=lambda item: (
            priority_sort_value(
                calculate_priority(item)
            ),
            -int(
                getattr(
                    item,
                    "needed",
                    0
                ) or 0
            )
        )
    )

    for item in sorted_items[:5]:

        product_code = getattr(
            item,
            "product_code",
            "Producto"
        )

        size = getattr(
            item,
            "size",
            "-"
        )

        display_size = format_size_for_display(
            size
        )

        branch = getattr(
            item,
            "branch",
            "-"
        )

        risk_key = build_alert_risk_key(
            branch=branch,
            product_code=product_code,
            size=size
        )

        priority = calculate_priority(
            item
        )

        stock = int(
            getattr(
                item,
                "current_stock",
                0
            ) or 0
        )

        needed = int(
            getattr(
                item,
                "needed",
                0
            ) or 0
        )

        products.append({

            "id": risk_key,

            "risk_key": risk_key,

            "name": f"{product_code} - Talle {display_size}",

            "status": product_status_from_priority(
                priority
            ),

            "stock": stock,

            "needed": needed,

            "priority": priority,

            "branch": branch,

            "product_code": product_code,

            "size": str(
                size
            ),

            "product_status": getattr(
                item,
                "product_status",
                "ACTIVE_PRODUCT"
            ),

            "company_total_stock": getattr(
                item,
                "company_total_stock",
                None
            ),

            "company_total_sales": getattr(
                item,
                "company_total_sales",
                None
            ),

            "branch_type": getattr(
                item,
                "branch_type",
                None
            ),

            "branch_group": getattr(
                item,
                "branch_group",
                None
            )
        })

    return products
def calculate_average_health(
    ranking
):

    if not ranking:

        return 0

    total = sum(
        item["health"]
        for item in ranking
    )

    return int(
        total / len(ranking)
    )

def calculate_branch_risk_profile(
    items
):

    critical = 0
    high = 0
    medium = 0
    pending_units = 0

    for item in items:

        priority = calculate_priority(
            item
        )

        if priority == "CRITICAL":
            critical += 1

        elif priority == "HIGH":
            high += 1

        else:
            medium += 1

        risk = getattr(
            item,
            "risk",
            None
        )

        pending_units += int(
            getattr(
                risk,
                "residual_need",
                getattr(item, "needed", 0)
            ) or 0
        )

    return {
        "critical": critical,
        "high": high,
        "medium": medium,
        "pending_units": pending_units
    }


def calculate_branch_health_from_risk(
    items
):

    profile = calculate_branch_risk_profile(
        items
    )

    penalty = (
        profile["critical"] * 10
        +
        profile["high"] * 5
        +
        profile["medium"] * 2
        +
        min(
            profile["pending_units"] * 0.3,
            20
        )
    )

    return max(
        int(100 - penalty),
        0
    )

def branch_risk_level(
    health
):

    if health >= 85:

        return "Salud alta"

    if health >= 70:

        return "Riesgo medio"

    if health >= 50:

        return "Riesgo alto"

    return "Riesgo crítico"


def product_status_from_priority(
    priority
):

    if priority == "CRITICAL":

        return "Riesgo de quiebre"

    if priority == "HIGH":

        return "Quiebre rápido"

    return "Reposición parcial"


def get_item_branch(
    item
):

    return (
        getattr(item, "branch", None)
        or getattr(item, "sucursal", None)
        or getattr(item, "store", None)
        or "-"
    )


def get_item_product_code(
    item
):

    return (
        getattr(item, "product_code", None)
        or getattr(item, "barcode", None)
        or getattr(item, "cod_barra", None)
        or getattr(item, "code", None)
        or "Producto"
    )


def get_item_size(
    item
):

    return str(
        getattr(item, "size", None)
        or getattr(item, "talle", None)
        or "-"
    )


def get_item_stock(
    item
):

    return int(
        getattr(item, "stock", None)
        or getattr(item, "quantity", None)
        or getattr(item, "cantidad", None)
        or 0
    )


def normalize_text(
    value
):

    return str(
        value
    ).strip().lower()


def build_alerts(
    decisions,
    transfers,
    stock_items=None,
    deposito_items=None
):

    cases = build_replenishment_cases(
        decisions=decisions,
        transfers=transfers,
        stock_items=stock_items,
        deposito_items=deposito_items
    )

    return build_alert_response_from_cases(
        cases=cases,
        include_cases=True
    )


def build_replenishment_cases(
    decisions,
    transfers,
    stock_items=None,
    deposito_items=None
):

    transfer_map = build_transfer_quantity_map(
        transfers
    )

    cases = []

    for item in decisions or []:

        priority = calculate_priority(
            item
        )

        product_code = str(
            getattr(
                item,
                "product_code",
                "Producto"
            )
        )

        size = str(
            getattr(
                item,
                "size",
                "-"
            )
        )

        display_size = format_size_for_display(
            size
        )

        branch = str(
            getattr(
                item,
                "branch",
                "-"
            )
        )

        sold = safe_int_value(
            getattr(
                item,
                "units_sold",
                0
            )
        )

        stock = safe_int_value(
            getattr(
                item,
                "current_stock",
                0
            )
        )

        needed = safe_int_value(
            getattr(
                item,
                "needed",
                0
            )
        )

        key = make_matching_key(
            branch,
            product_code,
            size
        )

        replenished = min(
            transfer_map.get(
                key,
                0
            ),
            needed
        )

        residual_need = max(
            needed - replenished,
            0
        )

        sold_period_days = safe_int_value(
            getattr(
                item,
                "working_days",
                6
            )
        ) or 6

        average_velocity = round(
            sold / sold_period_days,
            1
        ) if sold > 0 and sold_period_days > 0 else 0.0

        risk_days = calculate_risk_days(
            item
        )

        risk = getattr(
            item,
            "risk",
            None
        )

        coverage_days = getattr(
            risk,
            "coverage_days",
            None
        )

        risk_key = build_alert_risk_key(
            branch=branch,
            product_code=product_code,
            size=size
        )

        alternative = build_exception_alternative(
            decision=item,
            residual_need=residual_need,
            decisions=decisions,
            transfers=transfers,
            stock_items=stock_items
        )

        status = replenishment_status(
            needed=needed,
            replenished=replenished
        )

        cases.append({
            "id": risk_key,
            "risk_key": risk_key,
            "branch_id": branch,
            "branch": branch,
            "product_code": product_code,
            "size": size,
            "priority": priority,
            "type": alert_type_from_replenishment(
                replenished=replenished
            ),
            "title": f"{product_code} - Talle {display_size}",
            "sold": sold,
            "sold_period_days": sold_period_days,
            "stock": stock,
            "average_velocity": average_velocity,
            "needed": needed,
            "automatic_replenished": replenished,
            "replenished": replenished,
            "residual_need": residual_need,
            "coverage_days": round(
                float(coverage_days),
                2
            ) if coverage_days is not None else None,
            "risk_days": risk_days,
            "reason": build_case_reason(
                needed=needed,
                replenished=replenished,
                residual_need=residual_need,
                f8_modified=False
            ),
            "status": status,
            "f8_modified": False,
            "product_status": "ACTIVE_PRODUCT",
            "company_total_stock": getattr(
                item,
                "company_total_stock",
                None
            ),
            "company_total_sales": getattr(
                item,
                "company_total_sales",
                None
            ),
            "branch_type": getattr(
                item,
                "branch_type",
                None
            ),
            "branch_group": getattr(
                item,
                "branch_group",
                None
            ),
            "gender": getattr(
                item,
                "gender",
                None
            ),
            "category": getattr(
                item,
                "category",
                None
            ),
            "alternative_action_type": alternative["action_type"],
            "alternative_origin": alternative["origin"],
            "alternative_destination": alternative["destination"],
            "alternative_quantity": alternative["quantity"],
            "alternative_message": alternative["message"],
            "alternative_confidence": alternative["confidence"],
            "created_at": "Ahora"
        })

    return cases


def build_alert_response_from_cases(
    cases,
    include_cases=False
):

    summary = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "total": 0
    }

    alerts = []

    for case in cases or []:

        residual = safe_int_value(
            case.get(
                "residual_need"
            )
        )

        if residual <= 0:
            continue

        priority = str(
            case.get(
                "priority",
                "MEDIUM"
            )
        ).upper()

        if priority == "CRITICAL":
            summary["critical"] += 1

        elif priority == "HIGH":
            summary["high"] += 1

        else:
            summary["medium"] += 1

        summary["total"] += 1
        alerts.append(
            dict(case)
        )

    alerts.sort(
        key=lambda item: priority_sort_value(
            item.get(
                "priority",
                "MEDIUM"
            )
        )
    )

    response = {
        "summary": summary,
        "alerts": alerts
    }

    if include_cases:
        response["cases"] = [
            dict(case)
            for case in cases or []
        ]

    return response


def rebuild_alert_cases_from_f8(
    cases,
    f8_rows=None
):

    if f8_rows is None:
        return [
            dict(case)
            for case in cases or []
        ]

    f8_map = build_f8_quantity_map(
        f8_rows
    )

    rebuilt = []

    for original in cases or []:

        case = dict(
            original
        )

        needed = safe_int_value(
            case.get(
                "needed"
            )
        )

        key = make_matching_key(
            case.get("branch"),
            case.get("product_code"),
            case.get("size")
        )

        replenished = min(
            f8_map.get(
                key,
                0
            ),
            needed
        )

        residual = max(
            needed - replenished,
            0
        )

        automatic_replenished = safe_int_value(
            case.get(
                "automatic_replenished",
                case.get(
                    "replenished"
                )
            )
        )

        f8_modified = replenished != automatic_replenished

        case["replenished"] = replenished
        case["residual_need"] = residual
        case["status"] = replenishment_status(
            needed=needed,
            replenished=replenished
        )
        case["type"] = alert_type_from_replenishment(
            replenished=replenished
        )
        case["f8_modified"] = f8_modified
        case["reason"] = build_case_reason(
            needed=needed,
            replenished=replenished,
            residual_need=residual,
            f8_modified=f8_modified
        )

        alternative_quantity = min(
            safe_int_value(
                case.get(
                    "alternative_quantity"
                )
            ),
            residual
        )

        case["alternative_quantity"] = alternative_quantity

        if residual > 0 and not case.get(
            "alternative_action_type"
        ):
            case["alternative_action_type"] = "MANUAL_REVIEW"
            case["alternative_message"] = (
                "El F8 actual quedó con una necesidad pendiente. "
                "Revise cantidades, destino o abastecimiento externo."
            )
            case["alternative_confidence"] = "LOW"

        rebuilt.append(
            case
        )

    return rebuilt


def build_transfer_quantity_map(
    transfers
):

    result = defaultdict(int)

    for transfer in transfers or []:

        key = make_matching_key(
            get_transfer_destination(
                transfer
            ),
            get_transfer_product_code(
                transfer
            ),
            get_transfer_size(
                transfer
            )
        )

        result[key] += safe_int_value(
            getattr(
                transfer,
                "quantity",
                0
            )
        )

    return result


def build_f8_quantity_map(
    rows
):

    result = defaultdict(int)

    for row in rows or []:

        destination = get_mapping_or_attribute(
            row,
            [
                "destination",
                "DESTINO"
            ]
        )

        code = get_mapping_or_attribute(
            row,
            [
                "code",
                "CODIGO",
                "product_code",
                "barcode"
            ]
        )

        size = get_mapping_or_attribute(
            row,
            [
                "size",
                "TALLE"
            ]
        )

        quantity = safe_int_value(
            get_mapping_or_attribute(
                row,
                [
                    "quantity",
                    "CANTIDAD"
                ],
                0
            )
        )

        if quantity <= 0:
            continue

        result[
            make_matching_key(
                destination,
                code,
                size
            )
        ] += quantity

    return result


def build_exception_alternative(
    decision,
    residual_need,
    decisions,
    transfers,
    stock_items
):

    branch = str(
        getattr(
            decision,
            "branch",
            ""
        )
    )

    if residual_need <= 0:
        return manual_review_alternative(
            branch=branch,
            message="La necesidad ya fue cubierta por el F8 automático."
        )

    if not stock_items:
        return manual_review_alternative(
            branch=branch
        )

    product_code = str(
        getattr(
            decision,
            "product_code",
            ""
        )
    )

    size = str(
        getattr(
            decision,
            "size",
            ""
        )
    )

    outbound = defaultdict(int)

    for transfer in transfers or []:

        source_key = make_source_matching_key(
            get_transfer_origin(
                transfer
            ),
            get_transfer_product_code(
                transfer
            ),
            get_transfer_size(
                transfer
            )
        )

        outbound[source_key] += safe_int_value(
            getattr(
                transfer,
                "quantity",
                0
            )
        )

    demand_keys = {
        make_source_matching_key(
            getattr(item, "branch", ""),
            getattr(item, "product_code", ""),
            getattr(item, "size", "")
        )
        for item in decisions or []
    }

    sources = {}

    for item in stock_items or []:

        item_code = str(
            getattr(
                item,
                "barcode",
                getattr(
                    item,
                    "product_code",
                    ""
                )
            )
        )

        item_size = str(
            getattr(
                item,
                "size",
                ""
            )
        )

        if normalize_matching_value(item_code) != normalize_matching_value(product_code):
            continue

        if normalize_matching_value(item_size) != normalize_matching_value(size):
            continue

        origin = str(
            getattr(
                item,
                "branch",
                ""
            )
        )

        if not origin:
            continue

        if is_deposito_branch(
            origin
        ):
            continue

        if normalize_matching_value(origin) == normalize_matching_value(branch):
            continue

        source_key = make_source_matching_key(
            origin,
            item_code,
            item_size
        )

        if source_key not in sources:
            sources[source_key] = {
                "origin": origin,
                "stock": 0,
                "representative": item
            }

        sources[source_key]["stock"] += safe_int_value(
            getattr(
                item,
                "stock",
                0
            )
        )

    candidates = []

    for source_key, source in sources.items():

        remaining = max(
            source["stock"] - outbound.get(
                source_key,
                0
            ),
            0
        )

        if remaining <= 0:
            continue

        donor_has_recent_demand = source_key in demand_keys

        reserve = calculate_donor_reserve(
            donor=source["representative"],
            donor_has_recent_demand=donor_has_recent_demand
        )

        # Solo se ofrece como acción manual el stock protegido que el motor
        # automático dejó deliberadamente en el origen. Si quedara stock por
        # encima de la reserva, el sistema debió haberlo utilizado y no debe
        # presentarlo como una recomendación posterior.
        if remaining > reserve:
            continue

        if not can_transfer_between_branches(
            origin=source["origin"],
            destination=branch,
            product=decision,
            product_exists_in_destination=True,
            is_outlet_candidate=False
        ):
            continue

        quantity = min(
            residual_need,
            remaining
        )

        if quantity <= 0:
            continue

        candidates.append({
            "origin": source["origin"],
            "quantity": quantity,
            "remaining": remaining
        })

    if not candidates:
        return manual_review_alternative(
            branch=branch
        )

    candidates.sort(
        key=lambda item: (
            item["quantity"],
            item["remaining"]
        ),
        reverse=True
    )

    best = candidates[0]

    return {
        "action_type": "USE_PROTECTED_STOCK",
        "origin": best["origin"],
        "destination": branch,
        "quantity": best["quantity"],
        "confidence": "MEDIUM",
        "message": (
            f"Acción excepcional: usar {best['quantity']} unidad(es) de "
            f"stock protegido en {best['origin']}. El motor automático no "
            "usa esa reserva para evitar dejar la sucursal sin stock."
        )
    }


def manual_review_alternative(
    branch,
    message=None
):

    return {
        "action_type": "MANUAL_REVIEW",
        "origin": "",
        "destination": branch,
        "quantity": 0,
        "confidence": "LOW",
        "message": message or (
            "No queda stock transferible bajo las reglas automáticas. "
            "Revise abastecimiento externo, cantidades o una redistribución manual."
        )
    }


def alert_type_from_replenishment(
    replenished
):

    if safe_int_value(
        replenished
    ) > 0:
        return "Reposición parcial"

    return "Sin reposición"


def replenishment_status(
    needed,
    replenished
):

    needed = safe_int_value(
        needed
    )

    replenished = safe_int_value(
        replenished
    )

    if needed > 0 and replenished >= needed:
        return "COMPLETED"

    if replenished > 0:
        return "PARTIAL"

    return "WITHOUT_REPLENISHMENT"


def build_case_reason(
    needed,
    replenished,
    residual_need,
    f8_modified=False
):

    needed = safe_int_value(
        needed
    )

    replenished = safe_int_value(
        replenished
    )

    residual_need = safe_int_value(
        residual_need
    )

    if residual_need <= 0:
        return (
            f"Necesidad cubierta: el F8 incluye {replenished} de "
            f"{needed} unidad(es) requeridas."
        )

    if f8_modified:
        return (
            f"El F8 fue editado. Se necesitaban {needed} unidad(es), "
            f"actualmente incluye {replenished} y quedan {residual_need} "
            "pendientes."
        )

    if replenished > 0:
        return (
            f"Reposición automática parcial: se necesitaban {needed} "
            f"unidad(es), el sistema agregó {replenished} al F8 y quedan "
            f"{residual_need} pendientes."
        )

    return (
        f"Sin reposición automática: se necesitaban {needed} unidad(es) "
        f"y quedan {residual_need} pendientes porque no había stock "
        "transferible bajo las reglas configuradas."
    )


def make_matching_key(
    branch,
    product_code,
    size
):

    return (
        normalize_matching_value(branch),
        normalize_matching_value(product_code),
        normalize_matching_value(size)
    )


def make_source_matching_key(
    origin,
    product_code,
    size
):

    return make_matching_key(
        origin,
        product_code,
        size
    )


def normalize_matching_value(
    value
):

    normalized = normalize_product_text(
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


def get_mapping_or_attribute(
    item,
    names,
    default=""
):

    if isinstance(
        item,
        dict
    ):

        for name in names:

            if name in item and item[name] is not None:
                return item[name]

        return default

    for name in names:

        value = getattr(
            item,
            name,
            None
        )

        if value is not None:
            return value

    return default


def safe_int_value(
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


def calculate_risk_days(item):

    risk = getattr(
        item,
        "risk",
        None
    )

    coverage_days = getattr(
        risk,
        "coverage_days",
        None
    )

    if coverage_days is None:

        return 0

    try:

        days = int(
            round(
                float(coverage_days)
            )
        )

    except Exception:

        return 0

    if days < 0:

        return 0

    if days > 365:

        return 0

    return days


def priority_sort_value(priority):

    if priority == "CRITICAL":

        return 0

    if priority == "HIGH":

        return 1

    return 2

def build_alert_risk_key(
    branch,
    product_code,
    size
):

    return (
        f"{normalize_alert_key_value(branch)}"
        f"__{normalize_alert_key_value(product_code)}"
        f"__{normalize_alert_key_value(size)}"
    )


def normalize_alert_key_value(
    value
):

    return str(
        value
    ).strip().lower().replace(
        " ",
        "_"
    )


def build_activity_feed(decisions):

    activities = []

    for item in decisions[:50]:

        priority = calculate_priority(item)

        activities.append({

            "title": f"{item.product_code} - {item.size}",

            "branch": item.branch,

            "priority": priority,

            "reason": item.risk.final_priority,

            "suggested": item.needed
        })

    return activities

def build_activity_dashboard(
    decisions,
    transfers
):

    transfer_map = defaultdict(int)
    origin_map = {}

    movements = 0

    for transfer in transfers:

        quantity = int(
            getattr(
                transfer,
                "quantity",
                0
            ) or 0
        )

        movements += quantity

        destination = get_transfer_destination(
            transfer
        )

        product_code = get_transfer_product_code(
            transfer
        )

        size = get_transfer_size(
            transfer
        )

        origin = get_transfer_origin(
            transfer
        )

        key = (
            destination,
            product_code,
            size
        )

        transfer_map[key] += quantity

        if key not in origin_map:

            origin_map[key] = origin

    completed = 0
    partial = 0
    without_replenishment = 0

    activities = []

    for item in decisions:

        branch = getattr(
            item,
            "branch",
            "-"
        )

        product_code = getattr(
            item,
            "product_code",
            "Producto"
        )

        size = str(
            getattr(
                item,
                "size",
                "-"
            )
        )

        needed = int(
            getattr(
                item,
                "needed",
                0
            ) or 0
        )

        key = (
            branch,
            product_code,
            size
        )

        replenished = int(
            transfer_map.get(
                key,
                0
            ) or 0
        )

        origin = origin_map.get(
            key,
            "Sin origen disponible"
        )

        priority = calculate_priority(
            item
        )

        status = activity_status(
            needed=needed,
            replenished=replenished
        )

        activity_type = activity_type_from_status(
            status
        )

        if status == "COMPLETED":

            completed += 1

        elif status == "PARTIAL":

            partial += 1

        else:

            without_replenishment += 1

        activities.append({

            "id": f"{branch}-{product_code}-{size}",

            "type": activity_type,

            "status": status,

            "title": activity_title(
                product_code=product_code,
                size=size,
                replenished=replenished,
                needed=needed,
                status=status
            ),

            "product": product_code,

            "size": size,

            "origin": origin,

            "destination": branch,

            "branch": branch,

            "priority": priority,

            "reason": activity_reason(
                priority=priority,
                status=status,
                needed=needed,
                replenished=replenished
            ),

            "suggested": replenished,

            "time": "Ahora",

            "action_taken": activity_action_taken(
                status=status
            )
        })

    return {
        "summary": {
            "movements": movements,
            "completed": completed,
            "partial": partial,
            "without_replenishment": without_replenishment
        },
        "activities": activities
    }

def get_transfer_destination(transfer):

    return (
        getattr(transfer, "destination", None)
        or getattr(transfer, "receiver_branch", None)
        or getattr(transfer, "to_branch", None)
        or "-"
    )


def get_transfer_origin(transfer):

    return (
        getattr(transfer, "origin", None)
        or getattr(transfer, "donor_branch", None)
        or getattr(transfer, "from_branch", None)
        or "Depósito Central"
    )


def get_transfer_product_code(transfer):

    return (
        getattr(transfer, "barcode", None)
        or getattr(transfer, "product_code", None)
        or getattr(transfer, "code", None)
        or "Producto"
    )


def get_transfer_size(transfer):

    return str(
        getattr(transfer, "size", None)
        or getattr(transfer, "talle", None)
        or "-"
    )


def activity_status(
    needed,
    replenished
):

    if needed <= 0:

        return "SYSTEM_DECISION"

    if replenished <= 0:

        return "WITHOUT_REPLENISHMENT"

    if replenished >= needed:

        return "COMPLETED"

    return "PARTIAL"


def activity_type_from_status(status):

    if status == "COMPLETED":

        return "MOVEMENT_COMPLETED"

    if status == "PARTIAL":

        return "PARTIAL_REPLENISHMENT"

    if status == "WITHOUT_REPLENISHMENT":

        return "WITHOUT_REPLENISHMENT"

    return "SYSTEM_DECISION"


def activity_title(
    product_code,
    size,
    replenished,
    needed,
    status
):

    display_size = format_size_for_display(
        size
    )

    if status == "WITHOUT_REPLENISHMENT":

        return (
            f"No se repone {product_code} - T{display_size}"
        )

    quantity = replenished if replenished > 0 else needed

    return (
        f"{quantity} unidades de {product_code} - T{display_size}"
    )

def activity_reason(
    priority,
    status,
    needed,
    replenished
):

    if status == "COMPLETED":

        return (
            "Reposición completa realizada. "
            "La necesidad fue cubierta."
        )

    if status == "PARTIAL":

        remaining = max(
            needed - replenished,
            0
        )

        return (
            "Reposición parcial ejecutada. "
            f"Quedan {remaining} unidades pendientes."
        )

    if status == "WITHOUT_REPLENISHMENT":

        return (
            "Sin reposición por falta de stock disponible "
            "en sucursales donantes o depósito."
        )

    return (
        "Decisión generada por el sistema."
    )


def activity_action_taken(status):

    if status == "COMPLETED":

        return "Reposición completa realizada."

    if status == "PARTIAL":

        return "Reposición parcial realizada."

    if status == "WITHOUT_REPLENISHMENT":

        return "Sin reposición disponible."

    return "Decisión registrada."   