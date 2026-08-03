from __future__ import annotations

import re
import unicodedata


BRANCH_CATALOG_VERSION = "2026-07-29.1"


def _branch(
    code: str,
    name: str,
    group: str,
    branch_type: str,
    discipline: str,
    *,
    is_depot: bool = False,
    is_selling: bool = True,
    is_outlet: bool = False,
    accepts_adult: bool = True,
    accepts_kids: bool = True,
    kids_profile: str = "LIMITED",
    working_days: tuple[int, ...] = (0, 1, 2, 3, 4, 5),
    demand_weight: float = 1.0,
    outlet_priority: int | None = None,
    sales_channel: str = "STORE",
) -> dict:
    return {
        "code": code,
        "name": name,
        "group": group,
        "branch_type": branch_type,
        "discipline": discipline,
        "is_depot": is_depot,
        "is_selling": is_selling,
        "is_outlet": is_outlet,
        "accepts_adult": accepts_adult,
        "accepts_kids": accepts_kids,
        "kids_profile": kids_profile,
        "working_days": list(working_days),
        "demand_weight": demand_weight,
        "outlet_priority": outlet_priority,
        "sales_channel": sales_channel,
        "distance_band": "CENTRAL" if is_depot else "NEAR",
        "return_block_days": 7,
    }


BRANCH_CATALOG = (
    _branch("DIAGONAL_80", "Diagonal 80", "MATEU", "LINE", "MULTI"),
    _branch("CALLE_47", "Calle 47", "MATEU", "LINE", "MULTI"),
    _branch("CALLE_49", "Calle 49", "MATEU", "LINE", "MULTI"),
    _branch(
        "CALLE_8",
        "Calle 8",
        "MATEU",
        "KIDS",
        "KIDS",
        accepts_adult=False,
        kids_profile="EXCLUSIVE",
    ),
    _branch("PLAZA_ITALIA", "Plaza Italia", "MATEU", "LINE", "MULTI"),
    _branch(
        "CALLE_12",
        "Calle 12",
        "MATEU",
        "LINE",
        "MULTI",
        demand_weight=1.15,
    ),
    _branch(
        "CALLE_55",
        "Calle 55",
        "MATEU",
        "OUTLET",
        "MULTI",
        is_outlet=True,
        demand_weight=0.95,
        outlet_priority=3,
    ),
    _branch("BERISSO", "Berisso", "MATEU", "LINE", "MULTI"),
    _branch("ENSENADA", "Ensenada", "MATEU", "LINE", "MULTI"),
    _branch("LOS_HORNOS", "Los Hornos", "MATEU", "LINE", "MULTI"),
    _branch(
        "AV_44",
        "Av. 44",
        "MATEU",
        "OUTLET",
        "MULTI",
        is_outlet=True,
        outlet_priority=2,
    ),
    _branch(
        "GONNET",
        "Gonnet",
        "MATEU",
        "OUTLET",
        "MULTI",
        is_outlet=True,
        kids_profile="FULL_DEPARTMENT",
        working_days=(0, 1, 2, 3, 4, 5, 6),
        demand_weight=1.25,
        outlet_priority=1,
    ),
    _branch("CITY_BELL", "City Bell", "MATEU", "LINE", "MULTI"),
    _branch("AURELIUS_5", "Aurelius 5", "AURELIUS", "LINE", "URBAN"),
    _branch("AURELIUS_10", "Aurelius 10", "AURELIUS", "LINE", "URBAN"),
    _branch(
        "AURELIUS_12",
        "Aurelius 12",
        "AURELIUS",
        "LINE",
        "URBAN",
        demand_weight=1.10,
    ),
    _branch(
        "AURELIUS_CITY_BELL",
        "Aurelius City Bell",
        "AURELIUS",
        "LINE",
        "URBAN",
    ),
    _branch(
        "ADIDAS_7",
        "Adidas 7",
        "ADIDAS",
        "EXCLUSIVE",
        "PERFORMANCE",
    ),
    _branch(
        "ADIDAS_12",
        "Adidas 12",
        "ADIDAS",
        "EXCLUSIVE",
        "PERFORMANCE",
    ),
    _branch(
        "ADIDAS_5",
        "Adidas 5",
        "ADIDAS",
        "EXCLUSIVE",
        "ORIGINALS",
    ),
    _branch(
        "DEPOSITO",
        "Depósito",
        "OPERATIONS",
        "DEPOT",
        "LOGISTICS",
        is_depot=True,
        is_selling=False,
        kids_profile="ALL",
        sales_channel="DEPOT",
    ),
    _branch(
        "ECOMMERCE",
        "Ecommerce",
        "ECOMMERCE",
        "ECOMMERCE",
        "MULTI",
        working_days=(0, 1, 2, 3, 4, 5, 6),
        kids_profile="ALL",
        sales_channel="ONLINE",
    ),
)

BRANCH_BY_CODE = {
    item["code"]: item
    for item in BRANCH_CATALOG
}


def normalize_branch_key(value: object) -> str:
    text = "" if value is None else str(value).strip()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        char
        for char in text
        if not unicodedata.combining(char)
    )
    return re.sub(r"[^A-Z0-9]", "", text.upper())


BRANCH_ALIASES = {
    normalize_branch_key(alias): code
    for code, aliases in {
        "DIAGONAL_80": ("DIAGONAL_80", "Diagonal 80", "Diagonal80"),
        "CALLE_47": ("CALLE_47", "Calle 47", "47"),
        "CALLE_49": ("CALLE_49", "Calle 49", "49"),
        "CALLE_8": ("CALLE_8", "Calle 8", "Calle 8 Kids", "8 Kids"),
        "PLAZA_ITALIA": ("PLAZA_ITALIA", "Plaza Italia"),
        "CALLE_12": ("CALLE_12", "Calle 12", "12"),
        "CALLE_55": (
            "CALLE_55",
            "Calle 55",
            "Calle 55 Outlet",
            "55 Outlet",
        ),
        "BERISSO": ("BERISSO", "Berisso"),
        "ENSENADA": ("ENSENADA", "Ensenada"),
        "LOS_HORNOS": ("LOS_HORNOS", "Los Hornos"),
        "AV_44": (
            "AV_44",
            "Av 44",
            "Av. 44",
            "Avenida 44",
            "Calle 44",
            "44 Outlet",
        ),
        "GONNET": (
            "GONNET",
            "Gonnet",
            "Gonnet Outlet",
            "Outlet Gonnet",
            "14-Outlet Gonnet",
            "14 Outlet Gonnet",
            "14-Gonnet",
        ),
        "CITY_BELL": ("CITY_BELL", "City Bell"),
        "AURELIUS_5": ("AURELIUS_5", "Aurelius 5"),
        "AURELIUS_10": ("AURELIUS_10", "Aurelius 10"),
        "AURELIUS_12": ("AURELIUS_12", "Aurelius 12"),
        "AURELIUS_CITY_BELL": (
            "AURELIUS_CITY_BELL",
            "Aurelius City Bell",
            "Aurelius CB",
        ),
        "ADIDAS_7": ("ADIDAS_7", "Adidas 7"),
        "ADIDAS_12": ("ADIDAS_12", "Adidas 12"),
        "ADIDAS_5": (
            "ADIDAS_5",
            "Adidas 5",
            "Adidas Originals",
            "Originals",
        ),
        "DEPOSITO": (
            "DEPOSITO",
            "Depósito",
            "Deposito",
            "Depósito Central",
        ),
        "ECOMMERCE": (
            "ECOMMERCE",
            "E-commerce",
            "Mercado Libre",
            "ML",
        ),
    }.items()
    for alias in aliases
}


def resolve_branch_code(value: object) -> str | None:
    return BRANCH_ALIASES.get(normalize_branch_key(value))


def legacy_profiles() -> dict[str, dict]:
    profiles: dict[str, dict] = {}
    for branch in BRANCH_CATALOG:
        key = normalize_branch_key(branch["code"])
        profiles[key] = {
            "name": branch["name"],
            "group": branch["group"],
            "type": branch["branch_type"],
            "working_days": len(branch["working_days"]),
            "demand_weight": branch["demand_weight"],
            "accepts_kids": branch["accepts_kids"],
            "accepts_adult": branch["accepts_adult"],
            "is_outlet": branch["is_outlet"],
            "outlet_priority": branch["outlet_priority"],
        }
    return profiles


def legacy_aliases() -> dict[str, str]:
    return {
        alias: normalize_branch_key(code)
        for alias, code in BRANCH_ALIASES.items()
    }
