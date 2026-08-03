from app.engine.excel_loader import (
    load_stock_file,
    load_deposito_file
)

from app.db.repositories.f8_draft_repository import (
    get_f8_draft_by_id
)

from app.core.paths import (
    STOCK_FILE,
    DEPOSITO_FILE
)

from app.core.product_rules import (
    normalize_text as normalize_product_text
)


STOCK_PATH = str(STOCK_FILE)
DEPOSITO_PATH = str(DEPOSITO_FILE)


INVALID_ORIGINS = {
    "",
    "-",
    "PENDIENTE_DEFINIR",
    "SIN_ORIGEN_DISPONIBLE",
    "NONE",
    "NULL"
}


def get_f8_draft_validation(
    draft_id
):

    draft = get_f8_draft_by_id(
        draft_id
    )

    if draft is None:
        return None

    row_results = []

    can_confirm = bool(
        draft.rows
    )

    for row in sorted(
        draft.rows,
        key=lambda item: item.row_order
    ):

        validation = validate_f8_row_data(
            draft_id=draft_id,
            data={
                "origin": row.origin,
                "destination": row.destination,
                "code": row.code,
                "size": row.size,
                "quantity": row.quantity
            },
            row_id=row.id
        )

        row_results.append({
            "row_id": row.id,
            "is_valid": validation["is_valid"],
            "message": validation["message"],
            "max_quantity": validation["max_quantity"],
            "available_quantity": validation["available_quantity"]
        })

        if not validation["is_valid"]:
            can_confirm = False

    return {
        "draft_id": draft_id,
        "can_confirm": can_confirm,
        "rows": row_results
    }


def validate_f8_draft_or_raise(
    draft_id
):

    validation = get_f8_draft_validation(
        draft_id
    )

    if validation is None:
        raise ValueError(
            "F8 Draft no encontrado"
        )

    if not validation["can_confirm"]:

        if not validation["rows"]:
            raise ValueError(
                "El F8 no contiene filas para confirmar."
            )

        invalid_rows = [
            row
            for row in validation["rows"]
            if not row["is_valid"]
        ]

        first_error = (
            invalid_rows[0]["message"]
            if invalid_rows
            else "El F8 contiene filas inválidas."
        )

        raise ValueError(
            first_error
        )

    return validation


def validate_f8_row_data(
    draft_id,
    data,
    row_id=None
):

    origin = clean_value(
        data.get("origin")
    )

    destination = clean_value(
        data.get("destination")
    )

    code = clean_value(
        data.get("code")
    )

    size = clean_value(
        data.get("size")
    )

    quantity = safe_int(
        data.get("quantity")
    )

    if normalize_key(origin) in INVALID_ORIGINS:

        return invalid_result(
            "La fila no tiene un origen válido."
        )

    if destination == "":

        return invalid_result(
            "La fila no tiene destino."
        )

    if code == "":

        return invalid_result(
            "La fila no tiene código de producto."
        )

    if size == "":

        return invalid_result(
            "La fila no tiene talle."
        )

    if quantity <= 0:

        return invalid_result(
            "La cantidad debe ser mayor a 0."
        )

    if normalize_branch_key(origin) == normalize_branch_key(destination):

        return invalid_result(
            "El origen y el destino no pueden ser iguales."
        )

    duplicate = find_duplicate_row(
        draft_id=draft_id,
        origin=origin,
        destination=destination,
        code=code,
        size=size,
        row_id=row_id
    )

    if duplicate is not None:

        return invalid_result(
            "Ya existe una fila igual en este F8."
        )

    source = find_stock_source(
        origin=origin,
        code=code,
        size=size,
        draft_id=draft_id,
        row_id=row_id
    )

    if source is None:

        return invalid_result(
            "El origen no tiene stock disponible para ese producto y talle."
        )

    available_quantity = source["available_quantity"]

    if quantity > available_quantity:

        return {
            "is_valid": False,
            "message": (
                f"Stock insuficiente. Disponible real: {available_quantity}."
            ),
            "max_quantity": available_quantity,
            "available_quantity": available_quantity
        }

    return {
        "is_valid": True,
        "message": "Fila válida.",
        "max_quantity": available_quantity,
        "available_quantity": available_quantity
    }


def get_f8_row_options(
    draft_id,
    row_id
):

    draft = get_f8_draft_by_id(
        draft_id
    )

    if draft is None:
        return None

    target_row = None

    for row in draft.rows:

        if row.id == row_id:
            target_row = row
            break

    if target_row is None:
        return None

    code = clean_value(
        target_row.code
    )

    size = clean_value(
        target_row.size
    )

    origin = clean_value(
        target_row.origin
    )

    sources = get_product_sources(
        code=code,
        size=size,
        draft_id=draft_id,
        row_id=row_id
    )

    origins = [
        {
            "origin": item["origin"],
            "stock_quantity": item["stock_quantity"],
            "committed_quantity": item["committed_quantity"],
            "available_quantity": item["available_quantity"]
        }
        for item in sources
        if item["available_quantity"] > 0
    ]

    sizes = get_available_sizes_for_code(
        code=code,
        origin=origin
    )

    destinations = get_available_destinations(
        exclude_origin=origin
    )

    validation = validate_f8_row_data(
        draft_id=draft_id,
        row_id=row_id,
        data={
            "origin": target_row.origin,
            "destination": target_row.destination,
            "code": target_row.code,
            "size": target_row.size,
            "quantity": target_row.quantity
        }
    )

    return {
        "draft_id": draft_id,
        "row_id": row_id,
        "origins": origins,
        "sizes": sizes,
        "destinations": destinations,
        "validation": validation
    }


def get_product_sources(
    code,
    size,
    draft_id=None,
    row_id=None
):

    sources = []

    stock_items = load_stock_file(
        STOCK_PATH
    )

    deposito_items = load_deposito_file(
        DEPOSITO_PATH
    )

    all_items = []

    all_items.extend(
        stock_items or []
    )

    all_items.extend(
        deposito_items or []
    )

    grouped = {}

    for item in all_items:

        item_code = get_item_code(
            item
        )

        item_size = get_item_size(
            item
        )

        if normalize_key(item_code) != normalize_key(code):
            continue

        if normalize_key(item_size) != normalize_key(size):
            continue

        origin = get_item_branch(
            item
        )

        origin = canonical_branch_name(
            origin
        )

        key = normalize_branch_key(
            origin
        )

        if key not in grouped:

            grouped[key] = {
                "origin": origin,
                "stock_quantity": 0
            }

        grouped[key]["stock_quantity"] += get_item_stock(
            item
        )

    for item in grouped.values():

        committed = calculate_committed_quantity(
            draft_id=draft_id,
            origin=item["origin"],
            code=code,
            size=size,
            row_id=row_id
        )

        available = max(
            item["stock_quantity"] - committed,
            0
        )

        sources.append({
            "origin": item["origin"],
            "stock_quantity": item["stock_quantity"],
            "committed_quantity": committed,
            "available_quantity": available
        })

    sources.sort(
        key=lambda item: item["available_quantity"],
        reverse=True
    )

    return sources


def find_stock_source(
    origin,
    code,
    size,
    draft_id=None,
    row_id=None
):

    sources = get_product_sources(
        code=code,
        size=size,
        draft_id=draft_id,
        row_id=row_id
    )

    for source in sources:

        if normalize_branch_key(
            source["origin"]
        ) == normalize_branch_key(
            origin
        ):

            return source

    return None


def calculate_committed_quantity(
    draft_id,
    origin,
    code,
    size,
    row_id=None
):

    if draft_id is None:
        return 0

    draft = get_f8_draft_by_id(
        draft_id
    )

    if draft is None:
        return 0

    total = 0

    for row in draft.rows:

        if row_id is not None and row.id == row_id:
            continue

        if normalize_branch_key(row.origin) != normalize_branch_key(origin):
            continue

        if normalize_key(row.code) != normalize_key(code):
            continue

        if normalize_key(row.size) != normalize_key(size):
            continue

        total += safe_int(
            row.quantity
        )

    return total


def find_duplicate_row(
    draft_id,
    origin,
    destination,
    code,
    size,
    row_id=None
):

    draft = get_f8_draft_by_id(
        draft_id
    )

    if draft is None:
        return None

    for row in draft.rows:

        if row_id is not None and row.id == row_id:
            continue

        if normalize_branch_key(row.origin) != normalize_branch_key(origin):
            continue

        if normalize_branch_key(row.destination) != normalize_branch_key(destination):
            continue

        if normalize_key(row.code) != normalize_key(code):
            continue

        if normalize_key(row.size) != normalize_key(size):
            continue

        return row

    return None


def get_available_sizes_for_code(
    code,
    origin=None
):

    stock_items = load_stock_file(
        STOCK_PATH
    )

    deposito_items = load_deposito_file(
        DEPOSITO_PATH
    )

    all_items = []

    all_items.extend(
        stock_items or []
    )

    all_items.extend(
        deposito_items or []
    )

    sizes = set()

    for item in all_items:

        if normalize_key(
            get_item_code(item)
        ) != normalize_key(
            code
        ):
            continue

        if origin is not None and origin != "":

            if normalize_branch_key(
                get_item_branch(item)
            ) != normalize_branch_key(
                origin
            ):
                continue

        size = get_item_size(
            item
        )

        if size:
            sizes.add(
                size
            )

    return sorted(
        list(
            sizes
        )
    )


def get_available_destinations(
    exclude_origin=None
):

    stock_items = load_stock_file(
        STOCK_PATH
    )

    branches = set()

    for item in stock_items or []:

        branch = get_item_branch(
            item
        )

        if not branch:
            continue

        if exclude_origin and normalize_branch_key(
            branch
        ) == normalize_branch_key(
            exclude_origin
        ):
            continue

        branches.add(
            branch
        )

    return sorted(
        list(
            branches
        )
    )


def invalid_result(
    message
):

    return {
        "is_valid": False,
        "message": message,
        "max_quantity": 0,
        "available_quantity": 0
    }


def get_item_branch(
    item
):

    return (
        getattr(item, "branch", None)
        or getattr(item, "sucursal", None)
        or getattr(item, "store", None)
        or ""
    )


def get_item_code(
    item
):

    return (
        getattr(item, "barcode", None)
        or getattr(item, "product_code", None)
        or getattr(item, "code", None)
        or getattr(item, "cod_barra", None)
        or ""
    )


def get_item_size(
    item
):

    return str(
        getattr(item, "size", None)
        or getattr(item, "talle", None)
        or ""
    )


def get_item_stock(
    item
):

    return safe_int(
        getattr(item, "stock", None)
        or getattr(item, "quantity", None)
        or getattr(item, "cantidad", None)
        or 0
    )


def clean_value(
    value
):

    if value is None:
        return ""

    return str(
        value
    ).strip()


def normalize_key(
    value
):

    return normalize_product_text(
        clean_value(
            value
        )
    ).replace(
        " ",
        "_"
    )


def normalize_branch_key(
    value
):

    normalized = normalize_product_text(
        clean_value(
            value
        )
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


def canonical_branch_name(
    value
):

    if normalize_branch_key(
        value
    ) == "DEPOSITOCENTRAL":
        return "Depósito Central"

    return clean_value(
        value
    )


def safe_int(
    value
):

    if value is None:
        return 0

    try:

        return int(
            float(
                value
            )
        )

    except (
        TypeError,
        ValueError
    ):

        return 0