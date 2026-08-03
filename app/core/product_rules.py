import math
import re
import unicodedata


FAMILY_APPAREL = "APPAREL"
FAMILY_FOOTWEAR = "FOOTWEAR"
FAMILY_ACCESSORY = "ACCESSORY"
FAMILY_VARIOUS = "VARIOUS"


CATEGORY_APPAREL = "01-INDUMENTARIA"
CATEGORY_FOOTWEAR = "02-CALZADO"
CATEGORY_ACCESSORY = "03-ACCESORIOS"
CATEGORY_VARIOUS = "04-VARIOS"


GENDER_HOMBRE = "HOMBRE"
GENDER_DAMA = "DAMA"
GENDER_UNISEX = "UNISEX"
GENDER_NINO = "NINO"
GENDER_INFANTE = "INFANTE"
GENDER_VARIOS = "VARIOS"


ONE_SIZE = "UNICO"

SIZE_SYSTEM_AR = "AR"
SIZE_SYSTEM_UK = "UK"
SIZE_SYSTEM_US = "US"
SIZE_SYSTEM_EU = "EU"
SIZE_SYSTEM_ALPHA = "ALPHA"
SIZE_SYSTEM_AGE = "AGE"
SIZE_SYSTEM_NUMERIC = "NUMERIC"
SIZE_SYSTEM_OTHER = "OTHER"


def normalize_text(
    value
):

    if value is None:
        return ""

    try:

        if isinstance(
            value,
            float
        ) and math.isnan(
            value
        ):
            return ""

    except Exception:
        pass

    text = str(
        value
    ).strip()

    text = unicodedata.normalize(
        "NFKD",
        text
    )

    text = "".join(
        char
        for char in text
        if not unicodedata.combining(
            char
        )
    )

    return text.strip().upper()


def normalize_category(
    value
):

    text = normalize_text(
        value
    )

    if text == "":
        return CATEGORY_VARIOUS

    if text.startswith("01") or "INDUMENTARIA" in text:
        return CATEGORY_APPAREL

    if text.startswith("02") or "CALZADO" in text:
        return CATEGORY_FOOTWEAR

    if text.startswith("03") or "ACCESORIO" in text or "ACCESORIOS" in text:
        return CATEGORY_ACCESSORY

    if text.startswith("04") or "VARIOS" in text:
        return CATEGORY_VARIOUS

    return CATEGORY_VARIOUS


def normalize_gender(
    value
):

    text = normalize_text(
        value
    )

    if text == "":
        return GENDER_VARIOS

    if text in [
        "HOMBRE",
        "MASCULINO",
        "MEN",
        "MAN"
    ]:
        return GENDER_HOMBRE

    if text in [
        "DAMA",
        "MUJER",
        "FEMENINO",
        "WOMAN",
        "WOMEN"
    ]:
        return GENDER_DAMA

    if text in [
        "UNISEX",
        "UNI"
    ]:
        return GENDER_UNISEX

    if text in [
        "NINO",
        "NIÑO",
        "KIDS",
        "JUNIOR",
        "JR"
    ]:
        return GENDER_NINO

    if text in [
        "INFANTE",
        "BEBE",
        "BEBÉ",
        "BABY"
    ]:
        return GENDER_INFANTE

    return GENDER_VARIOS


def classify_product_family(
    category
):

    normalized = normalize_category(
        category
    )

    if normalized == CATEGORY_APPAREL:
        return FAMILY_APPAREL

    if normalized == CATEGORY_FOOTWEAR:
        return FAMILY_FOOTWEAR

    if normalized == CATEGORY_ACCESSORY:
        return FAMILY_ACCESSORY

    return FAMILY_VARIOUS


def normalize_size(
    value,
    category=None,
    gender=None
):

    family = classify_product_family(
        category
    )

    if is_empty(
        value
    ):

        if family == FAMILY_ACCESSORY:
            return ONE_SIZE

        return ""

    raw = str(
        value
    ).strip()

    half_size = _normalize_half_size(
        raw
    )

    if half_size is not None:
        return half_size

    if is_numeric_value(
        raw
    ):
        return normalize_numeric_size(
            raw
        )

    text = normalize_text(
        raw
    )

    text = text.replace(
        " ",
        ""
    )

    one_size_values = [
        "U",
        "UNICO",
        "UNICA",
        "TU",
        "TALLEUNICO",
        "ONESIZE",
        "OS"
    ]

    if text in one_size_values:
        return ONE_SIZE

    alpha_aliases = {
        "EXTRASMALL": "XS",
        "SMALL": "S",
        "MEDIUM": "M",
        "LARGE": "L",
        "EXTRALARGE": "XL",
    }

    if text in alpha_aliases:
        return alpha_aliases[
            text
        ]

    numbered_xl = re.fullmatch(
        r"(\d+)XL",
        text
    )

    if numbered_xl:
        x_count = int(
            numbered_xl.group(1)
        )
        if x_count > 0:
            return f"{'X' * x_count}L"

    if text in [
        "JR",
        "JUNIOR"
    ]:
        return "JR"

    if text in [
        "SR",
        "SENIOR"
    ]:
        return "SR"

    month_match = re.match(
        r"^(\d+)(M|MES|MESES)$",
        text
    )

    if month_match:
        return f"{month_match.group(1)}M"

    year_match = re.match(
        r"^(\d+)(A|ANO|ANOS|AÑOS)$",
        text
    )

    if year_match:
        return f"{year_match.group(1)}A"

    if is_kids_x_size_pattern(
        text
    ):
        return text

    if is_alpha_size_pattern(
        text
    ):
        return text

    return text


def normalize_size_system(
    value=None,
    *,
    brand=None,
    category=None,
    size=None
):
    text = normalize_text(
        value
    )
    compact = re.sub(
        r"[\s_-]+",
        "",
        text
    )
    aliases = {
        "AR": SIZE_SYSTEM_AR,
        "ARG": SIZE_SYSTEM_AR,
        "ARGENTINA": SIZE_SYSTEM_AR,
        "ARGENTINO": SIZE_SYSTEM_AR,
        "UK": SIZE_SYSTEM_UK,
        "GB": SIZE_SYSTEM_UK,
        "INGLES": SIZE_SYSTEM_UK,
        "US": SIZE_SYSTEM_US,
        "USA": SIZE_SYSTEM_US,
        "EEUU": SIZE_SYSTEM_US,
        "EU": SIZE_SYSTEM_EU,
        "EUR": SIZE_SYSTEM_EU,
        "EUROPEO": SIZE_SYSTEM_EU,
        "ALPHA": SIZE_SYSTEM_ALPHA,
        "LETRA": SIZE_SYSTEM_ALPHA,
        "LETRAS": SIZE_SYSTEM_ALPHA,
        "AGE": SIZE_SYSTEM_AGE,
        "EDAD": SIZE_SYSTEM_AGE,
        "NUMERIC": SIZE_SYSTEM_NUMERIC,
        "NUMERICO": SIZE_SYSTEM_NUMERIC,
        "OTHER": SIZE_SYSTEM_OTHER,
        "OTRO": SIZE_SYSTEM_OTHER,
    }
    if compact:
        return aliases.get(
            compact,
            text
        )

    family = classify_product_family(
        category
    )
    normalized_brand = normalize_text(
        brand
    )
    if family == FAMILY_FOOTWEAR:
        if "ADIDAS" in normalized_brand:
            return SIZE_SYSTEM_UK
        if (
            "NIKE" in normalized_brand
            or "JORDAN" in normalized_brand
        ):
            return SIZE_SYSTEM_US
        if normalized_brand in {
            "TOPPER",
            "KAPPA",
            "FOOTY",
        }:
            return SIZE_SYSTEM_AR

    size_type = detect_size_type(
        size
    )
    if size_type == "ALPHA":
        return SIZE_SYSTEM_ALPHA
    if size_type in {
        "AGE_MONTH",
        "AGE_YEAR",
        "KIDS_X",
    }:
        return SIZE_SYSTEM_AGE
    if size_type == "NUMERIC":
        return SIZE_SYSTEM_NUMERIC
    if size_type == "ONE_SIZE":
        return ONE_SIZE
    return SIZE_SYSTEM_OTHER


def size_sort_key(
    value,
    *,
    category=None,
    gender=None,
    size_system=None
):
    normalized = normalize_size(
        value,
        category=category,
        gender=gender,
    )
    if is_numeric_value(
        normalized
    ):
        return (
            10,
            float(normalized),
            "",
        )

    month_match = re.fullmatch(
        r"(\d+)M",
        normalized
    )
    if month_match:
        return (
            20,
            float(month_match.group(1)),
            "",
        )

    year_match = re.fullmatch(
        r"(\d+)A",
        normalized
    )
    if year_match:
        return (
            21,
            float(year_match.group(1)),
            "",
        )

    kids_x_match = re.fullmatch(
        r"(\d+)X",
        normalized
    )
    if kids_x_match:
        return (
            22,
            float(kids_x_match.group(1)),
            "",
        )

    alpha_rank = _alpha_size_rank(
        normalized
    )
    if alpha_rank is not None:
        return (
            30,
            alpha_rank,
            "",
        )

    if normalized == ONE_SIZE:
        return (
            40,
            0.0,
            "",
        )

    natural = re.sub(
        r"\d+",
        lambda match: match.group(0).zfill(12),
        normalized
    )
    return (
        90,
        0.0,
        natural
    )


def _normalize_half_size(
    value
):
    text = str(
        value
    ).strip()
    trailing_dash = re.fullmatch(
        r"(\d+)\s*[-–—]",
        text
    )
    if trailing_dash:
        return normalize_numeric_size(
            float(trailing_dash.group(1)) + 0.5
        )

    half_match = re.fullmatch(
        r"(\d+)\s*(?:½|1\s*[/⁄]\s*2)",
        text
    )
    if half_match:
        return normalize_numeric_size(
            float(half_match.group(1)) + 0.5
        )
    return None


def _alpha_size_rank(
    value
):
    if value == "M":
        return 120.0

    small_match = re.fullmatch(
        r"(X*)S",
        value
    )
    if small_match:
        return 110.0 - len(
            small_match.group(1)
        ) * 10

    large_match = re.fullmatch(
        r"(X*)L",
        value
    )
    if large_match:
        return 130.0 + len(
            large_match.group(1)
        ) * 10

    combined = {
        "XSS": 105.0,
        "SM": 115.0,
        "ML": 125.0,
        "LXL": 135.0,
        "XLXX": 145.0,
        "CHI": 110.0,
        "MED": 120.0,
        "GDE": 130.0,
        "KD": 200.0,
        "JR": 210.0,
        "SR": 220.0,
    }
    return combined.get(
        value
    )


def is_empty(
    value
):

    if value is None:
        return True

    try:

        if isinstance(
            value,
            float
        ) and math.isnan(
            value
        ):
            return True

    except Exception:
        pass

    text = str(
        value
    ).strip()

    return text in [
        "",
        "-",
        "nan",
        "NaN",
        "None",
        "NONE",
        "null",
        "NULL"
    ]


def is_numeric_value(
    value
):

    try:

        float(
            str(
                value
            ).replace(
                ",",
                "."
            )
        )

        return True

    except Exception:
        return False


def normalize_numeric_size(
    value
):

    number = float(
        str(
            value
        ).replace(
            ",",
            "."
        )
    )

    if number.is_integer():
        return str(
            int(
                number
            )
        )

    return str(
        number
    )

def is_alpha_size_pattern(
    value
):

    text = normalize_text(
        value
    )

    text = text.replace(
        " ",
        ""
    )

    if re.fullmatch(
        r"\d+XL",
        text
    ):
        return True

    return _alpha_size_rank(
        text
    ) is not None


def is_age_month_size_pattern(
    value
):

    text = normalize_text(
        value
    )

    text = text.replace(
        " ",
        ""
    )

    text = text.replace(
        "-",
        ""
    )

    return re.match(
        r"^\d+(M|MES|MESES)$",
        text
    ) is not None


def is_age_year_size_pattern(
    value
):

    text = normalize_text(
        value
    )

    text = text.replace(
        " ",
        ""
    )

    text = text.replace(
        "-",
        ""
    )

    return re.match(
        r"^\d+(A|ANO|ANOS|AÑOS)$",
        text
    ) is not None


def is_kids_x_size_pattern(
    value
):

    text = normalize_text(
        value
    )

    text = text.replace(
        " ",
        ""
    )

    text = text.replace(
        "-",
        ""
    )

    return re.match(
        r"^\d+X$",
        text
    ) is not None


def detect_size_type(
    size
):

    value = normalize_size(
        size
    )

    if value == ONE_SIZE:
        return "ONE_SIZE"

    if value in [
        "JR",
        "SR"
    ]:
        return "JR_SR"

    if is_age_month_size_pattern(
        value
    ):
        return "AGE_MONTH"

    if is_age_year_size_pattern(
        value
    ):
        return "AGE_YEAR"

    if is_kids_x_size_pattern(
        value
    ):
        return "KIDS_X"

    if is_alpha_size_pattern(
        value
    ):
        return "ALPHA"

    if is_numeric_value(
        value
    ):
        return "NUMERIC"

    return "UNKNOWN"


def apply_product_metadata(
    item,
    row
):

    category = normalize_category(
        get_row_value(
            row,
            [
                "CATEGORIA",
                "Categoria",
                "categoria",
                "category"
            ]
        )
    )

    gender = normalize_gender(
        get_row_value(
            row,
            [
                "GENERO",
                "Genero",
                "Género",
                "genero",
                "gender"
            ]
        )
    )

    original_size = getattr(
        item,
        "size",
        get_row_value(
            row,
            [
                "Talle",
                "TALLE",
                "talle",
                "size"
            ]
        )
    )

    normalized_size = normalize_size(
        original_size,
        category=category,
        gender=gender
    )

    safe_setattr(
        item,
        "category",
        category
    )

    safe_setattr(
        item,
        "gender",
        gender
    )

    safe_setattr(
        item,
        "product_family",
        classify_product_family(
            category
        )
    )

    safe_setattr(
        item,
        "size",
        normalized_size
    )

    safe_setattr(
        item,
        "size_type",
        detect_size_type(
            normalized_size
        )
    )

    return item


def copy_product_metadata(
    target,
    source
):

    for field in [
        "category",
        "gender",
        "product_family",
        "size_type"
    ]:

        safe_setattr(
            target,
            field,
            getattr(
                source,
                field,
                None
            )
        )

    return target


def get_row_value(
    row,
    names
):

    for name in names:

        try:

            value = row.get(
                name
            )

            if value is not None:
                return value

        except Exception:
            pass

        try:

            value = row[
                name
            ]

            if value is not None:
                return value

        except Exception:
            pass

    return None


def safe_setattr(
    item,
    name,
    value
):

    try:

        setattr(
            item,
            name,
            value
        )

    except Exception:
        pass


def get_product_family_from_item(
    item
):

    product_family = getattr(
        item,
        "product_family",
        None
    )

    if product_family:
        return product_family

    return classify_product_family(
        getattr(
            item,
            "category",
            None
        )
    )


def make_product_variant_key(
    item
):

    return (
        normalize_key(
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
        normalize_key(
            get_product_family_from_item(
                item
            )
        ),
        normalize_key(
            getattr(
                item,
                "gender",
                GENDER_VARIOS
            )
        ),
        normalize_key(
            getattr(
                item,
                "size",
                ""
            )
        )
    )


def make_branch_product_variant_key(
    item
):

    return (
        normalize_key(
            getattr(
                item,
                "branch",
                ""
            )
        ),
        *make_product_variant_key(
            item
        )
    )


def normalize_key(
    value
):

    return normalize_text(
        value
    ).replace(
        " ",
        "_"
    )


def is_deposito_branch(
    branch
):

    value = normalize_text(
        branch
    )

    return value in [
        "DEPOSITO",
        "DEPOSITO_CENTRAL",
        "DEPÓSITO",
        "DEPÓSITO_CENTRAL"
    ]


def calculate_donor_reserve(
    donor,
    donor_has_recent_demand=False
):

    if is_deposito_branch(
        getattr(
            donor,
            "branch",
            ""
        )
    ):
        return 0

    family = get_product_family_from_item(
        donor
    )

    if family == FAMILY_ACCESSORY:

        if donor_has_recent_demand:
            return 1

        return 0

    if family in [
        FAMILY_FOOTWEAR,
        FAMILY_APPAREL
    ]:
        return 1

    return 1


def build_transfer_reason_by_family(
    donor
):

    family = get_product_family_from_item(
        donor
    )

    if family == FAMILY_ACCESSORY:
        return "Transferencia de accesorio por demanda en destino"

    if family == FAMILY_APPAREL:
        return "Transferencia de indumentaria entre sucursales"

    if family == FAMILY_FOOTWEAR:
        return "Transferencia de calzado entre sucursales"

    return "Transferencia entre sucursales"


def format_size_for_display(
    size
):

    value = normalize_text(
        size
    )

    if value == ONE_SIZE:
        return "Único"

    return str(
        size
    )

PRODUCT_STATUS_ACTIVE = "ACTIVE_PRODUCT"
PRODUCT_STATUS_OUTLET_CANDIDATE = "OUTLET_CANDIDATE"

DEFAULT_OUTLET_STOCK_THRESHOLD = 10
DEFAULT_OUTLET_SALES_PROTECTION_THRESHOLD = 3


def calculate_total_stock_by_product_variant(
    stock_items,
    deposito_items=None
):

    result = {}

    all_items = []

    if stock_items:
        all_items.extend(
            stock_items
        )

    if deposito_items:
        all_items.extend(
            deposito_items
        )

    for item in all_items:

        key = make_product_variant_key(
            item
        )

        result[key] = result.get(
            key,
            0
        ) + getattr(
            item,
            "stock",
            0
        )

    return result


def calculate_total_sales_by_product_variant(
    sales_items
):

    result = {}

    if not sales_items:
        return result

    for item in sales_items:

        key = make_product_variant_key(
            item
        )

        result[key] = result.get(
            key,
            0
        ) + getattr(
            item,
            "units_sold",
            0
        )

    return result


def classify_product_status(
    total_stock,
    total_sales,
    stock_threshold=DEFAULT_OUTLET_STOCK_THRESHOLD,
    sales_protection_threshold=DEFAULT_OUTLET_SALES_PROTECTION_THRESHOLD
):

    if total_stock < stock_threshold and total_sales < sales_protection_threshold:
        return PRODUCT_STATUS_OUTLET_CANDIDATE

    return PRODUCT_STATUS_ACTIVE


def apply_product_status(
    item,
    total_stock,
    total_sales
):

    status = classify_product_status(
        total_stock=total_stock,
        total_sales=total_sales
    )

    safe_setattr(
        item,
        "product_status",
        status
    )

    safe_setattr(
        item,
        "company_total_stock",
        total_stock
    )

    safe_setattr(
        item,
        "company_total_sales",
        total_sales
    )

    return item


def is_outlet_candidate(
    item
):

    return getattr(
        item,
        "product_status",
        PRODUCT_STATUS_ACTIVE
    ) == PRODUCT_STATUS_OUTLET_CANDIDATE
