F8_COLUMNS = [
    "ORIGEN",
    "MARCA",
    "CODIGO",
    "ARTICULO",
    "DESCRIPCION",
    "DESTINO",
    "TALLE",
    "CANTIDAD"
]


def build_transfer_rows(
    transfers
):

    grouped = {}
    order = []

    for transfer in transfers or []:

        quantity = get_int_value(
            transfer,
            ["quantity", "cantidad", "replenished"]
        )

        if quantity <= 0:
            continue

        origin = get_text_value(
            transfer,
            [
                "origin",
                "origin_branch",
                "donor_branch",
                "from_branch",
                "source_branch"
            ],
            default=""
        )

        destination = get_text_value(
            transfer,
            ["destination", "receiver_branch", "to_branch", "branch"],
            default=""
        )

        code = get_text_value(
            transfer,
            ["barcode", "product_code", "codigo", "cod_barra", "code"],
            default=""
        )

        size = get_text_value(
            transfer,
            ["size", "talle"],
            default=""
        )

        if not origin or not destination or not code or not size:
            continue

        if normalize_row_key(origin) == normalize_row_key(destination):
            continue

        reason = get_text_value(
            transfer,
            ["description", "descripcion", "reason"],
            default=""
        )

        formatted_origin = format_origin(
            origin,
            reason
        )

        key = (
            normalize_row_key(formatted_origin),
            normalize_row_key(destination),
            normalize_row_key(code),
            normalize_row_key(size)
        )

        if key not in grouped:

            grouped[key] = {
                "ORIGEN": formatted_origin,
                "MARCA": get_text_value(
                    transfer,
                    ["brand", "marca"],
                    default=""
                ),
                "CODIGO": code,
                "ARTICULO": get_text_value(
                    transfer,
                    ["article", "articulo", "product_name"],
                    default=""
                ),
                "DESCRIPCION": reason,
                "DESTINO": destination,
                "TALLE": size,
                "CANTIDAD": 0
            }

            order.append(key)

        grouped[key]["CANTIDAD"] += quantity

    return [
        grouped[key]
        for key in order
        if grouped[key]["CANTIDAD"] > 0
    ]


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


def get_int_value(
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
                return int(value)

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
            return int(value)

        except Exception:
            continue

    return default


def format_origin(
    value,
    reason=""
):

    normalized = str(value).strip().upper()

    if normalized in [
        "DEPOSITO",
        "DEPÓSITO",
        "DEPOSITO CENTRAL",
        "DEPÓSITO CENTRAL"
    ]:
        return "Depósito Central"

    if value and str(value).strip() != "":
        return value

    if "sucursal" in str(reason).lower():
        return "Sucursal no identificada"

    return "Depósito Central"


def normalize_row_key(
    value
):

    text = str(
        value or ""
    ).strip().upper()

    replacements = str.maketrans(
        "ÁÉÍÓÚÜÑ",
        "AEIOUUN"
    )

    text = text.translate(
        replacements
    )

    compact = "".join(
        char
        for char in text
        if char.isalnum()
    )

    if compact in [
        "DEPOSITO",
        "DEPOSITOCENTRAL"
    ]:
        return "DEPOSITOCENTRAL"

    return compact
