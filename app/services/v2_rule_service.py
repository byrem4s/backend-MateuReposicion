from sqlalchemy.orm import Session

from app.db.models.v2_model import BusinessRuleV2, UserV2
from app.engine.v2_optimizer import AllocationRules
from app.services.audit_service import record_audit
from app.services.bootstrap_service import DEFAULT_RULES


ALLOCATION_RULE_KEYS = {
    "depot_first",
    "depot_reserve",
    "low_demand_daily_threshold",
    "low_demand_branch_reserve",
    "medium_high_demand_branch_reserve",
    "reserve_demand_horizon_days",
    "reserve_low_expected_units_threshold",
    "anti_ping_pong_days",
}


def get_rule_map(db: Session) -> dict:
    rows = db.query(BusinessRuleV2).all()
    return {
        row.key: row.value
        for row in rows
    }


def get_allocation_rules(db: Session) -> AllocationRules:
    values = get_rule_map(db)
    return AllocationRules(
        depot_first=bool(values.get("depot_first", True)),
        depot_reserve=int(values.get("depot_reserve", 0)),
        low_demand_daily_threshold=float(
            values.get("low_demand_daily_threshold", 0.5)
        ),
        low_demand_branch_reserve=int(
            values.get("low_demand_branch_reserve", 1)
        ),
        medium_high_demand_branch_reserve=int(
            values.get("medium_high_demand_branch_reserve", 2)
        ),
        reserve_demand_horizon_days=int(
            values.get("reserve_demand_horizon_days", 3)
        ),
        reserve_low_expected_units_threshold=float(
            values.get("reserve_low_expected_units_threshold", 1.0)
        ),
        anti_ping_pong_days=int(
            values.get("anti_ping_pong_days", 7)
        ),
    )


def update_rule(
    db: Session,
    *,
    actor: UserV2,
    key: str,
    value,
) -> BusinessRuleV2:
    row = db.get(BusinessRuleV2, key)
    if row is None:
        if key not in DEFAULT_RULES:
            raise ValueError("La regla no existe")
        _, description = DEFAULT_RULES[key]
        row = BusinessRuleV2(
            key=key,
            value=value,
            description=description,
        )
        db.add(row)
    else:
        row.value = value
        row.version += 1
        row.updated_by_id = actor.id
    db.flush()

    if key in ALLOCATION_RULE_KEYS:
        get_allocation_rules(db)

    record_audit(
        db,
        actor_user_id=actor.id,
        action="BUSINESS_RULE_UPDATED",
        entity_type="BUSINESS_RULE",
        entity_id=key,
        payload={
            "value": value,
            "version": row.version,
        },
    )
    db.commit()
    db.refresh(row)
    return row
