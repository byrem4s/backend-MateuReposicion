ANALYSIS_COLUMNS = [
    "SUCURSAL",
    "CODIGO",
    "TALLE",
    "REPONER",
    "NECESIDAD",
    "MOTIVO",
    "PRIORIDAD",
    "DETALLE"
]


def build_analysis_rows(
    decisions,
    transfers
):

    transfer_map = build_transfer_map(
        transfers
    )

    rows = []

    for decision in decisions:

        branch = get_text_value(
            decision,
            ["branch", "sucursal"]
        )

        code = get_text_value(
            decision,
            ["product_code", "barcode", "codigo"]
        )

        size = get_text_value(
            decision,
            ["size", "talle"]
        )

        needed = get_number_value(
            decision,
            ["needed", "necesidad"],
            default=0
        )

        replenished = transfer_map.get(
            make_key(
                branch,
                code,
                size
            ),
            0
        )

        residual_need = max(
            needed - replenished,
            0
        )

        risk = getattr(
            decision,
            "risk",
            None
        )

        coverage_days = get_number_value(
            risk,
            ["coverage_days"],
            default=0
        )

        row = {
            "SUCURSAL": branch,
            "CODIGO": code,
            "TALLE": size,
            "REPONER": int(replenished),
            "NECESIDAD": int(needed),
            "MOTIVO": build_reason(
                needed,
                replenished,
                coverage_days
            ),
            "PRIORIDAD": get_text_value(
                risk,
                ["final_priority", "priority"],
                default="-"
            ),
            "DETALLE": build_detail_message(
                coverage_days,
                residual_need
            )
        }

        rows.append(row)

    return rows


def build_transfer_map(
    transfers
):

    result = {}

    for transfer in transfers:

        destination = get_text_value(
            transfer,
            ["destination", "receiver_branch", "to_branch", "branch"]
        )

        code = get_text_value(
            transfer,
            ["barcode", "product_code", "codigo", "cod_barra", "code"]
        )

        size = get_text_value(
            transfer,
            ["size", "talle"]
        )

        quantity = get_number_value(
            transfer,
            ["quantity", "cantidad"],
            default=0
        )

        key = make_key(
            destination,
            code,
            size
        )

        result[key] = result.get(
            key,
            0
        ) + quantity

    return result


def make_key(
    branch,
    code,
    size
):

    return (
        normalize(branch),
        normalize(code),
        normalize(size)
    )


def build_reason(
    needed,
    replenished,
    coverage_days
):

    if replenished <= 0:
        return "Sin reposición"

    if replenished < needed:
        return "Reposición parcial"

    if coverage_days <= 3:
        return "Cobertura crítica"

    return "Reposición completa"


def build_detail_message(
    coverage_days,
    residual_need
):

    return (
        f"Cobertura estimada: {round(coverage_days, 1)} días | "
        f"Faltante residual: {int(residual_need)}"
    )


def get_text_value(
    item,
    names,
    default=""
):

    if item is None:
        return default

    if isinstance(item, dict):

        for name in names:

            value = item.get(name)

            if value is not None and str(value).strip() != "":
                return str(value).strip()

        return default

    for name in names:

        value = getattr(
            item,
            name,
            None
        )

        if value is not None and str(value).strip() != "":
            return str(value).strip()

    return default


def get_number_value(
    item,
    names,
    default=0
):

    if item is None:
        return default

    if isinstance(item, dict):

        for name in names:

            value = item.get(name)

            if value is None:
                continue

            try:
                return float(value)

            except Exception:
                continue

        return default

    for name in names:

        value = getattr(
            item,
            name,
            None
        )

        if value is None:
            continue

        try:
            return float(value)

        except Exception:
            continue

    return default


def normalize(
    value
):

    return str(value).strip().lower()