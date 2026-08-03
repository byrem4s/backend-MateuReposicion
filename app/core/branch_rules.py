import re

from app.core.product_rules import (
    GENDER_INFANTE,
    GENDER_NINO,
    GENDER_VARIOS,
    normalize_gender,
    normalize_text
)


BRANCH_GROUP_MATEU = "MATEU"
BRANCH_GROUP_AURELIUS = "AURELIUS"
BRANCH_GROUP_ADIDAS = "ADIDAS"
BRANCH_GROUP_UNKNOWN = "UNKNOWN"


BRANCH_TYPE_LINE = "LINE"
BRANCH_TYPE_KIDS = "KIDS"
BRANCH_TYPE_OUTLET = "OUTLET"
BRANCH_TYPE_URBAN = "URBAN"
BRANCH_TYPE_ADIDAS_PERFORMANCE = "ADIDAS_PERFORMANCE"
BRANCH_TYPE_ADIDAS_ORIGINALS = "ADIDAS_ORIGINALS"
BRANCH_TYPE_UNKNOWN = "UNKNOWN"


DEMAND_WEIGHT_HIGH = 1.10
DEMAND_WEIGHT_NORMAL = 1.00
DEMAND_WEIGHT_LOW = 0.90


BRANCH_PROFILES = {
    "DIAGONAL80": {
        "name": "diagonal 80",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_LINE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "CALLE47": {
        "name": "Calle 47",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_LINE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "CALLE49": {
        "name": "Calle 49",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_LINE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "CALLE8": {
        "name": "Calle 8",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_KIDS,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": False,
        "is_outlet": False,
        "outlet_priority": None
    },
    "PLAZAITALIA": {
        "name": "Plaza Italia",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_LINE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "CALLE12": {
        "name": "Calle 12",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_LINE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_HIGH,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "BERISSO": {
        "name": "Berisso",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_LINE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "GONNET": {
        "name": "Gonnet",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_OUTLET,
        "working_days": 7,
        "demand_weight": DEMAND_WEIGHT_HIGH,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": True,
        "outlet_priority": 1
    },
    "ENSENADA": {
        "name": "Ensenada",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_LINE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "LOSHORNOS": {
        "name": "Los Hornos",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_LINE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "CITYBELL": {
        "name": "City Bell",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_LINE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "CALLE65": {
        "name": "Calle 65",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_OUTLET,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_LOW,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": True,
        "outlet_priority": 3
    },
    "44": {
        "name": "44",
        "group": BRANCH_GROUP_MATEU,
        "type": BRANCH_TYPE_OUTLET,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": True,
        "outlet_priority": 2
    },
    "AURELIUS5": {
        "name": "Aurelius 5",
        "group": BRANCH_GROUP_AURELIUS,
        "type": BRANCH_TYPE_URBAN,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": False,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "AURELIUS12": {
        "name": "Aurelius 12",
        "group": BRANCH_GROUP_AURELIUS,
        "type": BRANCH_TYPE_URBAN,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_HIGH,
        "accepts_kids": False,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "AURELIUS47": {
        "name": "Aurelius 47",
        "group": BRANCH_GROUP_AURELIUS,
        "type": BRANCH_TYPE_URBAN,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": False,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "AURELIUSCB": {
        "name": "Aurelius CB",
        "group": BRANCH_GROUP_AURELIUS,
        "type": BRANCH_TYPE_URBAN,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": False,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "ADIDAS7": {
        "name": "Adidas 7",
        "group": BRANCH_GROUP_ADIDAS,
        "type": BRANCH_TYPE_ADIDAS_PERFORMANCE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "ADIDAS12": {
        "name": "Adidas 12",
        "group": BRANCH_GROUP_ADIDAS,
        "type": BRANCH_TYPE_ADIDAS_PERFORMANCE,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    },
    "ORIGINALS": {
        "name": "Originals",
        "group": BRANCH_GROUP_ADIDAS,
        "type": BRANCH_TYPE_ADIDAS_ORIGINALS,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": False,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    }
}

BRANCH_ALIASES = {
    "GONNETOUTLET": "GONNET",
    "GONNETLOCALOUTLET": "GONNET",
    "OUTLETGONNET": "GONNET",

    "CALLE44": "44",
    "44OUTLET": "44",
    "CALLE44OUTLET": "44",
    "OUTLET44": "44",

    "CALLE65OUTLET": "CALLE65",
    "65OUTLET": "CALLE65",
    "OUTLETCALLE65": "CALLE65",

    "CALLE8KIDS": "CALLE8",
    "CALLE8NINOS": "CALLE8",
    "CALLE8NIÑOS": "CALLE8",

    "ADIDASORIGINALS": "ORIGINALS",
    "ADIDASORIGINAL": "ORIGINALS"
}

# El catálogo V2 es la fuente única. Estas estructuras conservan la API
# utilizada por el motor legado mientras corrigen nombres y sucursales.
from app.core.branch_catalog import legacy_aliases, legacy_profiles

BRANCH_PROFILES = legacy_profiles()
BRANCH_ALIASES = legacy_aliases()

def normalize_branch_name(
    branch
):

    value = normalize_text(
        branch
    )

    value = re.sub(
        r"[^A-Z0-9]",
        "",
        value
    )

    return value

def get_branch_profile(
    branch
):

    key = normalize_branch_name(
        branch
    )

    key = BRANCH_ALIASES.get(
        key,
        key
    )

    profile = BRANCH_PROFILES.get(
        key
    )

    if profile:
        return profile

    return {
        "name": str(
            branch
        ),
        "group": BRANCH_GROUP_UNKNOWN,
        "type": BRANCH_TYPE_UNKNOWN,
        "working_days": 6,
        "demand_weight": DEMAND_WEIGHT_NORMAL,
        "accepts_kids": True,
        "accepts_adult": True,
        "is_outlet": False,
        "outlet_priority": None
    }

def get_branch_group(
    branch
):

    return get_branch_profile(
        branch
    ).get(
        "group",
        BRANCH_GROUP_UNKNOWN
    )


def get_branch_type(
    branch
):

    return get_branch_profile(
        branch
    ).get(
        "type",
        BRANCH_TYPE_UNKNOWN
    )


def get_branch_working_days(
    branch
):

    return get_branch_profile(
        branch
    ).get(
        "working_days",
        6
    )


def get_branch_demand_weight(
    branch
):

    return get_branch_profile(
        branch
    ).get(
        "demand_weight",
        DEMAND_WEIGHT_NORMAL
    )


def is_branch_outlet(
    branch
):

    return bool(
        get_branch_profile(
            branch
        ).get(
            "is_outlet",
            False
        )
    )


def get_outlet_priority(
    branch
):

    return get_branch_profile(
        branch
    ).get(
        "outlet_priority"
    )


def is_kids_gender(
    gender
):

    normalized = normalize_gender(
        gender
    )

    return normalized in [
        GENDER_NINO,
        GENDER_INFANTE
    ]


def is_adult_gender(
    gender
):

    normalized = normalize_gender(
        gender
    )

    return normalized not in [
        GENDER_NINO,
        GENDER_INFANTE
    ]


def branch_accepts_gender(
    branch,
    gender
):

    profile = get_branch_profile(
        branch
    )

    if is_kids_gender(
        gender
    ):
        return bool(
            profile.get(
                "accepts_kids",
                True
            )
        )

    return bool(
        profile.get(
            "accepts_adult",
            True
        )
    )


def branches_are_same_group(
    origin,
    destination
):

    return get_branch_group(
        origin
    ) == get_branch_group(
        destination
    )


def is_aurelius_branch(
    branch
):

    return get_branch_group(
        branch
    ) == BRANCH_GROUP_AURELIUS


def is_adidas_branch(
    branch
):

    return get_branch_group(
        branch
    ) == BRANCH_GROUP_ADIDAS


def is_adidas_performance_branch(
    branch
):

    return get_branch_type(
        branch
    ) == BRANCH_TYPE_ADIDAS_PERFORMANCE


def is_adidas_originals_branch(
    branch
):

    return get_branch_type(
        branch
    ) == BRANCH_TYPE_ADIDAS_ORIGINALS


def can_transfer_between_branches(
    origin,
    destination,
    product,
    product_exists_in_destination=False,
    is_outlet_candidate=False
):

    if origin == destination:
        return False

    product_gender = getattr(
        product,
        "gender",
        GENDER_VARIOS
    )

    if not branch_accepts_gender(
        destination,
        product_gender
    ):
        return False

    if is_outlet_candidate:
        return is_branch_outlet(
            destination
        )

    if is_branch_outlet(
        destination
    ):
        return False

    origin_group = get_branch_group(
        origin
    )

    destination_group = get_branch_group(
        destination
    )

    if origin_group == BRANCH_GROUP_UNKNOWN or destination_group == BRANCH_GROUP_UNKNOWN:
        return True

    if origin_group != destination_group:

        if product_exists_in_destination:
            return True

        return False

    if destination_group == BRANCH_GROUP_ADIDAS:

        origin_type = get_branch_type(
            origin
        )

        destination_type = get_branch_type(
            destination
        )

        if origin_type != destination_type and not product_exists_in_destination:
            return False

    if destination_group == BRANCH_GROUP_AURELIUS:

        if not product_exists_in_destination:
            return False

    return True


def find_best_outlet_destination(
    product,
    available_branches
):

    outlets = []

    product_gender = getattr(
        product,
        "gender",
        GENDER_VARIOS
    )

    for branch in available_branches:

        if not is_branch_outlet(
            branch
        ):
            continue

        if not branch_accepts_gender(
            branch,
            product_gender
        ):
            continue

        priority = get_outlet_priority(
            branch
        )

        if priority is None:
            continue

        outlets.append(
            {
                "branch": branch,
                "priority": priority
            }
        )

    if not outlets:
        return None

    outlets.sort(
        key=lambda item: item["priority"]
    )

    return outlets[0]["branch"]


def enrich_item_with_branch_profile(
    item
):

    branch = getattr(
        item,
        "branch",
        None
    )

    profile = get_branch_profile(
        branch
    )

    try:
        setattr(
            item,
            "branch_group",
            profile.get(
                "group"
            )
        )

        setattr(
            item,
            "branch_type",
            profile.get(
                "type"
            )
        )

        setattr(
            item,
            "branch_working_days",
            profile.get(
                "working_days",
                6
            )
        )

        setattr(
            item,
            "branch_demand_weight",
            profile.get(
                "demand_weight",
                DEMAND_WEIGHT_NORMAL
            )
        )

    except Exception:
        pass

    return item
