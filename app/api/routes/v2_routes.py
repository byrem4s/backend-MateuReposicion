import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_user,
    get_db,
    require_permission,
)
from app.api.schemas.auth_schema import (
    AdminPasswordResetResponseSchema,
    UserActiveSchema,
    UserCreateSchema,
    UserSchema,
)
from app.api.schemas.pagination_schema import PageSchema, page_payload
from app.api.schemas.v2_schema import (
    ApproveTransferSchema,
    BranchCreateSchema,
    BranchSchema,
    BranchUpdateSchema,
    CustomerRequestCreateSchema,
    CustomerRequestOptionSchema,
    DispatchTransferSchema,
    OptimizerRequestSchema,
    OptimizerResponseSchema,
    QuantityChangeSchema,
    ReceiveTransferSchema,
    RecommendationSchema,
    RejectTransferSchema,
    RuleSchema,
    RuleUpdateSchema,
    TransferCreateSchema,
    TransferSchema,
    VersionedActionSchema,
)
from app.core.authorization import Permission, UserRole
from app.db.models.v2_model import (
    AnalysisRunV2,
    BranchV2,
    BusinessRuleV2,
    RecommendationV2,
    TransferV2,
    UserV2,
)
from app.engine.v2_optimizer import (
    DemandNeed,
    RecentTransfer,
    SupplyPosition,
    optimize_replenishment,
)
from app.services.audit_service import record_audit
from app.services.auth_service import (
    create_user,
    serialize_user,
    set_user_active,
)
from app.services.password_reset_service import reset_password_by_admin
from app.services.v2_rule_service import (
    get_allocation_rules,
    get_rule_map,
    update_rule,
)
from app.services.v2_transfer_service import (
    approve_transfer,
    create_transfer,
    dispatch_transfer,
    get_transfer_for_actor,
    list_transfers,
    modify_transfer_quantity,
    receive_transfer,
    reject_transfer,
    serialize_transfer,
    start_preparation,
)
from app.services.customer_request_service import (
    create_customer_request,
    list_customer_request_options,
    list_customer_request_options_page,
)


router = APIRouter(prefix="/v2", tags=["V2"])


@router.get("/users", response_model=list[UserSchema])
def users(
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if actor.role not in {
        UserRole.SYSTEM_OWNER.value,
        UserRole.COMPANY_ADMIN.value,
    }:
        raise HTTPException(status_code=403, detail="Acceso denegado")
    return [
        serialize_user(user)
        for user in db.query(UserV2).order_by(UserV2.created_at.desc()).all()
    ]


@router.get("/users/page", response_model=PageSchema[UserSchema])
def users_page(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    role: str | None = Query(default=None),
    active: bool | None = Query(default=None),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if actor.role not in {UserRole.SYSTEM_OWNER.value, UserRole.COMPANY_ADMIN.value}:
        raise HTTPException(status_code=403, detail="Acceso denegado")
    query = db.query(UserV2)
    normalized_search = (search or "").strip()
    if normalized_search:
        pattern = f"%{normalized_search}%"
        query = query.filter(or_(
            UserV2.email.ilike(pattern),
            UserV2.first_name.ilike(pattern),
            UserV2.last_name.ilike(pattern),
        ))
    if role:
        query = query.filter(UserV2.role == role.strip().upper())
    if active is not None:
        query = query.filter(UserV2.active.is_(active))
    total = query.count()
    rows = query.order_by(UserV2.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()
    return page_payload(
        [serialize_user(user) for user in rows],
        page=page, page_size=page_size, total=total,
    )


@router.post(
    "/users",
    response_model=UserSchema,
    status_code=status.HTTP_201_CREATED,
)
def add_user(
    payload: UserCreateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return serialize_user(
            create_user(
                db,
                actor=actor,
                **payload.model_dump(),
            )
        )
    except (PermissionError, ValueError) as error:
        _raise_domain_error(error)


@router.patch("/users/{user_id}/active", response_model=UserSchema)
def change_user_active(
    user_id: int,
    payload: UserActiveSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target = db.get(UserV2, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Usuario inexistente")
    try:
        return serialize_user(
            set_user_active(
                db,
                actor=actor,
                target=target,
                active=payload.active,
            )
        )
    except (PermissionError, ValueError) as error:
        _raise_domain_error(error)


@router.post(
    "/users/{user_id}/reset-password",
    response_model=AdminPasswordResetResponseSchema,
)
def reset_user_password(
    user_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target = db.get(UserV2, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Usuario inexistente")
    try:
        temporary_password = reset_password_by_admin(
            db,
            actor=actor,
            target=target,
        )
        return {
            "message": (
                "Contraseña temporal generada. Se mostrará solamente ahora."
            ),
            "temporary_password": temporary_password,
            "user": serialize_user(target),
        }
    except (PermissionError, ValueError) as error:
        _raise_domain_error(error)


@router.get("/branches", response_model=list[BranchSchema])
def branches(
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(BranchV2)
    if actor.role == UserRole.BRANCH_MANAGER.value:
        query = query.filter(BranchV2.id == actor.branch_id)
    return [
        _serialize_branch(branch)
        for branch in query.order_by(BranchV2.name.asc()).all()
    ]


@router.post(
    "/branches",
    response_model=BranchSchema,
    status_code=status.HTTP_201_CREATED,
)
def add_branch(
    payload: BranchCreateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(actor)
    code = payload.code.strip().upper()
    if db.query(BranchV2).filter(BranchV2.code == code).first():
        raise HTTPException(status_code=409, detail="La sucursal ya existe")
    if payload.is_depot and (
        db.query(BranchV2).filter(BranchV2.is_depot.is_(True)).first()
    ):
        raise HTTPException(
            status_code=409,
            detail="Ya existe un depósito central",
        )
    branch = BranchV2(
        code=code,
        name=payload.name.strip(),
        is_depot=payload.is_depot,
        is_selling=payload.is_selling,
        business_group=payload.business_group.strip().upper(),
        branch_type=payload.branch_type.strip().upper(),
        discipline=payload.discipline.strip().upper(),
        sales_channel=payload.sales_channel.strip().upper(),
        is_outlet=payload.is_outlet,
        accepts_adult=payload.accepts_adult,
        accepts_kids=payload.accepts_kids,
        kids_profile=payload.kids_profile.strip().upper(),
        working_days=sorted(set(payload.working_days)),
        demand_weight=payload.demand_weight,
        outlet_priority=payload.outlet_priority,
        distance_band=payload.distance_band.strip().upper(),
        return_block_days=payload.return_block_days,
    )
    db.add(branch)
    db.flush()
    record_audit(
        db,
        actor_user_id=actor.id,
        action="BRANCH_CREATED",
        entity_type="BRANCH",
        entity_id=branch.id,
        payload={"code": branch.code},
    )
    db.commit()
    db.refresh(branch)
    return _serialize_branch(branch)


@router.patch("/branches/{branch_id}", response_model=BranchSchema)
def update_branch(
    branch_id: int,
    payload: BranchUpdateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(actor)
    branch = db.get(BranchV2, branch_id)
    if branch is None:
        raise HTTPException(status_code=404, detail="Sucursal inexistente")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(branch, key, value)
    record_audit(
        db,
        actor_user_id=actor.id,
        action="BRANCH_UPDATED",
        entity_type="BRANCH",
        entity_id=branch.id,
        payload=data,
    )
    db.commit()
    db.refresh(branch)
    return _serialize_branch(branch)


@router.get("/rules", response_model=list[RuleSchema])
def rules(
    _actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [
        _serialize_rule(rule)
        for rule in db.query(BusinessRuleV2)
        .order_by(BusinessRuleV2.key.asc())
        .all()
    ]


@router.put("/rules/{key}", response_model=RuleSchema)
def change_rule(
    key: str,
    payload: RuleUpdateSchema,
    actor: UserV2 = Depends(
        require_permission(Permission.MANAGE_RULES)
    ),
    db: Session = Depends(get_db),
):
    try:
        return _serialize_rule(
            update_rule(
                db,
                actor=actor,
                key=key,
                value=payload.value,
            )
        )
    except ValueError as error:
        _raise_domain_error(error)


@router.post(
    "/optimizer/preview",
    response_model=OptimizerResponseSchema,
)
def optimizer_preview(
    payload: OptimizerRequestSchema,
    _actor: UserV2 = Depends(
        require_permission(Permission.RUN_ANALYSIS)
    ),
    db: Session = Depends(get_db),
):
    try:
        result = _run_optimizer(db, payload)
    except ValueError as error:
        _raise_domain_error(error)
    return _serialize_optimization(result)


@router.post(
    "/optimizer/run",
    response_model=OptimizerResponseSchema,
    status_code=status.HTTP_201_CREATED,
)
def optimizer_run(
    payload: OptimizerRequestSchema,
    actor: UserV2 = Depends(
        require_permission(Permission.RUN_ANALYSIS)
    ),
    db: Session = Depends(get_db),
):
    try:
        result = _run_optimizer(db, payload)
    except ValueError as error:
        _raise_domain_error(error)
    serialized_input = json.dumps(
        payload.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )
    run = AnalysisRunV2(
        status="COMPLETED",
        algorithm_version=result.algorithm_version,
        rule_snapshot=get_rule_map(db),
        input_hash=hashlib.sha256(
            serialized_input.encode("utf-8")
        ).hexdigest(),
        source_updated_at=payload.source_updated_at,
        created_by_id=actor.id,
    )
    db.add(run)
    db.flush()

    recommendation_ids: list[int] = []
    for item in result.recommendations:
        row = RecommendationV2(
            run_id=run.id,
            origin_branch=item.origin,
            destination_branch=item.destination,
            sku=item.sku,
            size=item.size,
            needed_quantity=item.needed_quantity,
            recommended_quantity=item.quantity,
            fulfillment_status=item.fulfillment_status,
            priority_score=item.priority_score,
            reason=item.reason,
        )
        db.add(row)
        db.flush()
        recommendation_ids.append(row.id)
    record_audit(
        db,
        actor_user_id=actor.id,
        action="OPTIMIZER_RUN_CREATED",
        entity_type="ANALYSIS_RUN",
        entity_id=run.id,
        payload={
            "input_hash": run.input_hash,
            "recommendations": len(recommendation_ids),
        },
    )
    db.commit()
    response = _serialize_optimization(
        result,
        run_id=run.id,
        recommendation_ids=recommendation_ids,
    )
    return response


@router.post(
    "/recommendations/{recommendation_id}/transfer",
    response_model=TransferSchema,
    status_code=status.HTTP_201_CREATED,
)
def recommendation_to_transfer(
    recommendation_id: int,
    actor: UserV2 = Depends(
        require_permission(Permission.APPROVE_TRANSFER)
    ),
    db: Session = Depends(get_db),
):
    recommendation = db.get(RecommendationV2, recommendation_id)
    if recommendation is None:
        raise HTTPException(status_code=404, detail="Recomendación inexistente")
    origin = _branch_by_code(db, recommendation.origin_branch)
    destination = _branch_by_code(db, recommendation.destination_branch)
    try:
        transfer = create_transfer(
            db,
            actor=actor,
            origin_branch_id=origin.id,
            destination_branch_id=destination.id,
            sku=recommendation.sku,
            size=recommendation.size,
            needed_quantity=recommendation.needed_quantity,
            requested_quantity=recommendation.recommended_quantity,
            recommendation_id=recommendation.id,
        )
    except (PermissionError, ValueError) as error:
        _raise_domain_error(error)
    return serialize_transfer(db, transfer)


@router.get("/transfers", response_model=list[TransferSchema])
def transfers(
    transfer_status: str | None = Query(default=None, alias="status"),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [
        serialize_transfer(db, transfer)
        for transfer in list_transfers(
            db,
            actor=actor,
            status=transfer_status,
        )
    ]


@router.get("/transfers/page", response_model=PageSchema[TransferSchema])
def transfers_page(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    transfer_status: str | None = Query(default=None, alias="status"),
    view: str | None = Query(default=None),
    transfer_type: str | None = Query(default=None),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(TransferV2)
    if actor.role == UserRole.BRANCH_MANAGER.value:
        if actor.branch_id is None:
            return page_payload([], page=page, page_size=page_size, total=0)
        query = query.filter(or_(
            TransferV2.origin_branch_id == actor.branch_id,
            TransferV2.destination_branch_id == actor.branch_id,
        ))
    closed = {"COMPLETED", "REJECTED"}
    normalized_view = (view or "").strip().upper()
    if normalized_view == "ACTIVE":
        query = query.filter(~TransferV2.status.in_(closed))
    elif normalized_view == "CLOSED":
        query = query.filter(TransferV2.status.in_(closed))
    elif normalized_view == "PREPARE" and actor.branch_id is not None:
        query = query.filter(
            TransferV2.origin_branch_id == actor.branch_id,
            ~TransferV2.status.in_(closed),
        )
    elif normalized_view == "RECEIVE" and actor.branch_id is not None:
        query = query.filter(
            TransferV2.destination_branch_id == actor.branch_id,
            ~TransferV2.status.in_(closed),
        )
    if transfer_status:
        query = query.filter(TransferV2.status == transfer_status.strip().upper())
    if transfer_type:
        query = query.filter(
            TransferV2.transfer_type == transfer_type.strip().upper()
        )
    normalized_search = (search or "").strip()
    if normalized_search:
        pattern = f"%{normalized_search}%"
        branch_ids = [
            item[0] for item in db.query(BranchV2.id)
            .filter(BranchV2.name.ilike(pattern)).all()
        ]
        query = query.filter(or_(
            TransferV2.sku.ilike(pattern),
            TransferV2.size.ilike(pattern),
            TransferV2.public_id.ilike(pattern),
            TransferV2.request_note.ilike(pattern),
            TransferV2.origin_branch_id.in_(branch_ids),
            TransferV2.destination_branch_id.in_(branch_ids),
        ))
    total = query.count()
    rows = query.order_by(TransferV2.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()
    return page_payload(
        [serialize_transfer(db, transfer) for transfer in rows],
        page=page, page_size=page_size, total=total,
    )


@router.get(
    "/customer-requests/options",
    response_model=list[CustomerRequestOptionSchema],
)
def customer_request_options(
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return list_customer_request_options(db, actor=actor)
    except (LookupError, PermissionError, ValueError) as error:
        _raise_domain_error(error)


@router.get(
    "/customer-requests/options/page",
    response_model=PageSchema[CustomerRequestOptionSchema],
)
def customer_request_options_page(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    origin_branch_id: int | None = Query(default=None),
    category: str | None = Query(default=None, max_length=120),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        items, total = list_customer_request_options_page(
            db, actor=actor, page=page, page_size=page_size,
            search=search, origin_branch_id=origin_branch_id,
            category=category,
        )
        return page_payload(
            items, page=page, page_size=page_size, total=total,
        )
    except (LookupError, PermissionError, ValueError) as error:
        _raise_domain_error(error)


@router.post(
    "/customer-requests",
    response_model=TransferSchema,
    status_code=status.HTTP_201_CREATED,
)
def add_customer_request(
    payload: CustomerRequestCreateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        transfer = create_customer_request(
            db,
            actor=actor,
            origin_branch_id=payload.origin_branch_id,
            destination_branch_id=payload.destination_branch_id,
            sku=payload.sku,
            size=payload.size,
            quantity=payload.quantity,
            note=payload.note,
        )
        return serialize_transfer(db, transfer)
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_domain_error(error)


@router.post(
    "/transfers",
    response_model=TransferSchema,
    status_code=status.HTTP_201_CREATED,
)
def add_transfer(
    payload: TransferCreateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        transfer = create_transfer(
            db,
            actor=actor,
            **payload.model_dump(),
        )
    except (PermissionError, ValueError) as error:
        _raise_domain_error(error)
    return serialize_transfer(db, transfer)


@router.get("/transfers/{transfer_id}", response_model=TransferSchema)
def transfer_detail(
    transfer_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        transfer = get_transfer_for_actor(
            db,
            actor=actor,
            transfer_id=transfer_id,
        )
    except (LookupError, PermissionError) as error:
        _raise_domain_error(error)
    return serialize_transfer(db, transfer)


@router.post(
    "/transfers/{transfer_id}/approve",
    response_model=TransferSchema,
)
def approve(
    transfer_id: int,
    payload: ApproveTransferSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _transfer_action(
        db,
        actor,
        transfer_id,
        approve_transfer,
        approved_quantity=payload.quantity,
        expected_version=payload.version,
    )


@router.post(
    "/transfers/{transfer_id}/quantity",
    response_model=TransferSchema,
)
def change_quantity(
    transfer_id: int,
    payload: QuantityChangeSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _transfer_action(
        db,
        actor,
        transfer_id,
        modify_transfer_quantity,
        quantity=payload.quantity,
        expected_version=payload.version,
    )


@router.post(
    "/transfers/{transfer_id}/prepare",
    response_model=TransferSchema,
)
def prepare(
    transfer_id: int,
    payload: VersionedActionSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _transfer_action(
        db,
        actor,
        transfer_id,
        start_preparation,
        expected_version=payload.version,
    )


@router.post(
    "/transfers/{transfer_id}/dispatch",
    response_model=TransferSchema,
)
def dispatch(
    transfer_id: int,
    payload: DispatchTransferSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _transfer_action(
        db,
        actor,
        transfer_id,
        dispatch_transfer,
        dispatched_quantity=payload.quantity,
        expected_version=payload.version,
    )


@router.post(
    "/transfers/{transfer_id}/reject",
    response_model=TransferSchema,
)
def reject(
    transfer_id: int,
    payload: RejectTransferSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _transfer_action(
        db,
        actor,
        transfer_id,
        reject_transfer,
        reason=payload.reason,
        expected_version=payload.version,
    )


@router.post(
    "/transfers/{transfer_id}/receive",
    response_model=TransferSchema,
)
def receive(
    transfer_id: int,
    payload: ReceiveTransferSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _transfer_action(
        db,
        actor,
        transfer_id,
        receive_transfer,
        received_quantity=payload.received_quantity,
        discrepancy_note=payload.discrepancy_note,
        expected_version=payload.version,
    )


def _run_optimizer(db: Session, payload: OptimizerRequestSchema):
    return optimize_replenishment(
        needs=[
            DemandNeed(**item.model_dump())
            for item in payload.needs
        ],
        supplies=[
            SupplyPosition(**item.model_dump())
            for item in payload.supplies
        ],
        recent_transfers=[
            RecentTransfer(**item.model_dump())
            for item in payload.recent_transfers
        ],
        rules=get_allocation_rules(db),
    )


def _serialize_optimization(
    result,
    *,
    run_id: int | None = None,
    recommendation_ids: list[int] | None = None,
) -> dict:
    recommendation_ids = recommendation_ids or []
    recommendations = []
    for index, item in enumerate(result.recommendations):
        data = item.__dict__.copy()
        data["id"] = (
            recommendation_ids[index]
            if index < len(recommendation_ids)
            else None
        )
        recommendations.append(
            RecommendationSchema(**data).model_dump()
        )
    return {
        "run_id": run_id,
        "algorithm_version": result.algorithm_version,
        "recommendations": recommendations,
        "needs": [
            item.__dict__
            for item in result.needs
        ],
    }


def _transfer_action(
    db: Session,
    actor: UserV2,
    transfer_id: int,
    action,
    **kwargs,
):
    try:
        transfer = get_transfer_for_actor(
            db,
            actor=actor,
            transfer_id=transfer_id,
        )
        result = action(
            db,
            actor=actor,
            transfer=transfer,
            **kwargs,
        )
    except (
        LookupError,
        PermissionError,
        RuntimeError,
        ValueError,
    ) as error:
        _raise_domain_error(error)
    return serialize_transfer(db, result)


def _serialize_branch(branch: BranchV2) -> dict:
    return {
        "id": branch.id,
        "code": branch.code,
        "name": branch.name,
        "is_depot": branch.is_depot,
        "is_selling": branch.is_selling,
        "business_group": branch.business_group,
        "branch_type": branch.branch_type,
        "discipline": branch.discipline,
        "sales_channel": branch.sales_channel,
        "is_outlet": branch.is_outlet,
        "accepts_adult": branch.accepts_adult,
        "accepts_kids": branch.accepts_kids,
        "kids_profile": branch.kids_profile,
        "working_days": branch.working_days,
        "demand_weight": branch.demand_weight,
        "outlet_priority": branch.outlet_priority,
        "distance_band": branch.distance_band,
        "return_block_days": branch.return_block_days,
        "active": branch.active,
    }


def _serialize_rule(rule: BusinessRuleV2) -> dict:
    return {
        "key": rule.key,
        "value": rule.value,
        "description": rule.description,
        "version": rule.version,
        "updated_at": rule.updated_at,
    }


def _require_admin(actor: UserV2) -> None:
    if actor.role not in {
        UserRole.SYSTEM_OWNER.value,
        UserRole.COMPANY_ADMIN.value,
    }:
        raise HTTPException(status_code=403, detail="Acceso denegado")


def _branch_by_code(db: Session, code: str) -> BranchV2:
    branch = (
        db.query(BranchV2)
        .filter(BranchV2.code == code.strip().upper())
        .first()
    )
    if branch is None:
        raise HTTPException(
            status_code=409,
            detail=f"La sucursal {code} no está registrada",
        )
    return branch


def _raise_domain_error(error: Exception):
    if isinstance(error, PermissionError):
        status_code = 403
    elif isinstance(error, LookupError):
        status_code = 404
    elif isinstance(error, RuntimeError):
        status_code = 409
    else:
        status_code = 422
    raise HTTPException(status_code=status_code, detail=str(error)) from error
