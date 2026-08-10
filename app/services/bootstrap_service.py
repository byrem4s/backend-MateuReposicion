import os

from app.core.authorization import UserRole
from app.core.branch_catalog import (
    BRANCH_CATALOG,
    BRANCH_CATALOG_VERSION,
)
from app.core.security import hash_password
from app.db.database import SessionLocal
from app.db.models.v2_model import (
    BranchV2,
    BusinessRuleV2,
    UserV2,
)


DEFAULT_RULES = {
    "depot_first": (
        True,
        "El depósito se utiliza antes que cualquier sucursal donante.",
    ),
    "depot_reserve": (
        0,
        "El depósito puede utilizar la totalidad del stock disponible.",
    ),
    "low_demand_daily_threshold": (
        0.5,
        "Menos de 0,5 unidades por día se considera demanda baja.",
    ),
    "low_demand_branch_reserve": (
        1,
        "Reserva del donante cuando su demanda es baja.",
    ),
    "medium_high_demand_branch_reserve": (
        2,
        "Reserva del donante cuando su demanda es media o alta.",
    ),
    "anti_ping_pong_days": (
        7,
        "Máximo de días durante los cuales no se devuelve el mismo SKU-talle.",
    ),
    "shipment_weekdays": (
        [0, 2, 4],
        "Días habituales de envío: lunes, miércoles y viernes.",
    ),
    "target_coverage_days": (
        7,
        "Cobertura objetivo para calcular la reposición desde ventas.",
    ),
    "coverage_freight_cycles": (
        3,
        "Cantidad de prÃ³ximos fletes que debe cubrir la reposiciÃ³n.",
    ),
    "allocation_objective": (
        "BALANCED",
        "Objetivo de reparto: BALANCED, PRIORITY o LOGISTICS.",
    ),
    "reserve_demand_horizon_days": (
        3,
        "Horizonte típico entre dos movimientos de flete para evaluar reserva.",
    ),
    "reserve_low_expected_units_threshold": (
        1.0,
        "Demanda esperada máxima del donante para conservar una sola unidad.",
    ),
    "history_periods": (
        8,
        "Cantidad mÃ¡xima de perÃ­odos histÃ³ricos usados para suavizar demanda.",
    ),
    "history_half_life_periods": (
        2,
        "Vida media en perÃ­odos del promedio histÃ³rico ponderado.",
    ),
    "algorithm_version": (
        "2.3.0",
        "Versión activa del motor determinista de reposición.",
    ),
    "branch_catalog_version": (
        BRANCH_CATALOG_VERSION,
        "Versión del catálogo base de sucursales aplicado al sistema.",
    ),
}


def bootstrap_v2() -> None:
    db = SessionLocal()
    try:
        current_catalog_version = db.get(
            BusinessRuleV2,
            "branch_catalog_version",
        )
        sync_catalog = (
            current_catalog_version is None
            or current_catalog_version.value != BRANCH_CATALOG_VERSION
        )
        for key, (value, description) in DEFAULT_RULES.items():
            existing_rule = db.get(BusinessRuleV2, key)
            if existing_rule is None:
                db.add(
                    BusinessRuleV2(
                        key=key,
                        value=value,
                        description=description,
                    )
                )
            elif key == "algorithm_version" and existing_rule.value != value:
                existing_rule.value = value
                existing_rule.version += 1

        if sync_catalog:
            for item in BRANCH_CATALOG:
                branch = (
                    db.query(BranchV2)
                    .filter(BranchV2.code == item["code"])
                    .first()
                )
                if branch is None:
                    branch = BranchV2(code=item["code"], name=item["name"])
                    db.add(branch)
                branch.name = item["name"]
                branch.is_depot = item["is_depot"]
                branch.is_selling = item["is_selling"]
                branch.business_group = item["group"]
                branch.branch_type = item["branch_type"]
                branch.discipline = item["discipline"]
                branch.sales_channel = item["sales_channel"]
                branch.is_outlet = item["is_outlet"]
                branch.accepts_adult = item["accepts_adult"]
                branch.accepts_kids = item["accepts_kids"]
                branch.kids_profile = item["kids_profile"]
                branch.working_days = item["working_days"]
                branch.demand_weight = item["demand_weight"]
                branch.outlet_priority = item["outlet_priority"]
                branch.distance_band = item["distance_band"]
                branch.return_block_days = item["return_block_days"]
            if current_catalog_version is not None:
                current_catalog_version.value = BRANCH_CATALOG_VERSION
                current_catalog_version.version += 1

        owner = (
            db.query(UserV2)
            .filter(UserV2.role == UserRole.SYSTEM_OWNER.value)
            .first()
        )
        owner_password = os.getenv("OWNER_PASSWORD")
        if owner is None and owner_password:
            db.add(
                UserV2(
                    email=os.getenv(
                        "OWNER_EMAIL",
                        "owner@mateu.local",
                    ).strip().lower(),
                    password_hash=hash_password(owner_password),
                    first_name=os.getenv(
                        "OWNER_FIRST_NAME",
                        "System",
                    ).strip(),
                    last_name=os.getenv(
                        "OWNER_LAST_NAME",
                        "Owner",
                    ).strip(),
                    role=UserRole.SYSTEM_OWNER.value,
                    active=True,
                    protected=True,
                )
            )
        db.commit()
    finally:
        db.close()
