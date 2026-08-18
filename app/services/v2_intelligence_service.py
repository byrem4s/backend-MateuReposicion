from __future__ import annotations

import unicodedata
from collections import defaultdict
from math import ceil

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.authorization import UserRole
from app.db.models.v2_model import (
    BranchV2,
    ExcelBatchV2,
    ExcelCatalogRowV2,
    ExcelSaleRowV2,
    ExcelStockRowV2,
    RecommendationV2,
    UserV2,
)


MANAGEMENT_ROLES = {
    UserRole.SYSTEM_OWNER.value,
    UserRole.COMPANY_ADMIN.value,
}
COMPLETED_STATUSES = {"COMPLETED"}


def get_intelligence_dashboard(
    db: Session,
    *,
    actor: UserV2,
    batch_id: int | None = None,
    lists_limit: int | None = None,
) -> dict:
    branch = _actor_branch(db, actor)
    batch = _select_batch(
        db,
        actor=actor,
        branch=branch,
        batch_id=batch_id,
    )
    scope = "GLOBAL" if actor.role in MANAGEMENT_ROLES else "BRANCH"
    if batch is None:
        return _empty_dashboard(scope)

    details = list((batch.analysis_snapshot or {}).get("details", []))
    visible_codes = _visible_branch_codes(
        db,
        actor=actor,
        branch=branch,
        batch=batch,
        details=details,
    )
    visible_details = [
        item for item in details if item.get("branch") in visible_codes
    ]
    branches = {
        item.code: item
        for item in db.query(BranchV2)
        .filter(BranchV2.code.in_(visible_codes))
        .all()
    }
    historical_batches = _historical_batches(
        db,
        actor=actor,
        branch=branch,
        current=batch,
    )

    branch_summaries = []
    for branch_code in sorted(
        visible_codes,
        key=lambda code: branches.get(code).name if branches.get(code) else code,
    ):
        catalog_branch = branches.get(branch_code)
        if catalog_branch is None:
            continue
        branch_details = [
            item for item in visible_details if item.get("branch") == branch_code
        ]
        metrics = _metrics(branch_details)
        previous_score = _previous_branch_score(
            db,
            historical_batches,
            branch_code,
        )
        branch_summaries.append(
            {
                "branch_id": catalog_branch.id,
                "branch_code": catalog_branch.code,
                "branch_name": catalog_branch.name,
                "is_outlet": catalog_branch.is_outlet,
                **metrics,
                "previous_health_score": previous_score,
                "trend_delta": (
                    metrics["health_score"] - previous_score
                    if previous_score is not None
                    else None
                ),
            }
        )
    branch_summaries.sort(
        key=lambda item: (item["health_score"], item["branch_name"])
    )

    metrics = _metrics(visible_details)
    trend = _trend_points(
        db,
        actor=actor,
        branch=branch,
        batches=[*reversed(historical_batches[:7]), batch],
    )
    previous_score = trend[-2]["health_score"] if len(trend) > 1 else None
    alerts = _build_alerts(
        db,
        batch=batch,
        details=visible_details,
        branches=branches,
    )
    products = (
        _build_products(
            db,
            batch=batch,
            details=visible_details,
            branches=branches,
        )
        if lists_limit is None
        else []
    )
    outlet_conflicts_by_branch: dict[str, int] = defaultdict(int)
    for alert in alerts:
        if alert["reason_code"] in {"OUTLET_POLICY", "OUTLET_IN_LINE_STORE"}:
            outlet_conflicts_by_branch[alert["branch_code"]] += 1
    metrics["outlet_conflicts"] = sum(outlet_conflicts_by_branch.values())
    for summary in branch_summaries:
        summary["outlet_conflicts"] = outlet_conflicts_by_branch.get(
            summary["branch_code"],
            0,
        )
    payload = {
        "scope": scope,
        "batch": {
            "id": batch.id,
            "period_from": batch.period_from,
            "period_to": batch.period_to,
            "mode": batch.mode,
            "distributed": batch.distributed_at is not None,
        },
        "metrics": metrics,
        "previous_health_score": previous_score,
        "trend_delta": (
            metrics["health_score"] - previous_score
            if previous_score is not None
            else None
        ),
        "trend": trend,
        "branches": branch_summaries,
        "alerts": alerts,
        "products": products,
    }
    if lists_limit is not None:
        payload["alerts"] = alerts[:lists_limit]
        payload["products"] = products[:lists_limit]
    return payload


def get_intelligence_items_page(
    db: Session,
    *,
    actor: UserV2,
    kind: str,
    batch_id: int | None = None,
    page: int = 1,
    page_size: int = 40,
    search: str | None = None,
    branch_code: str | None = None,
    status: str | None = None,
) -> dict:
    if kind == "products" and (status or "").strip().upper() != "OUTLET":
        return _get_products_page(
            db,
            actor=actor,
            batch_id=batch_id,
            page=page,
            page_size=page_size,
            search=search,
            branch_code=branch_code,
            status=status,
        )
    dashboard = get_intelligence_dashboard(
        db,
        actor=actor,
        batch_id=batch_id,
    )
    items = list(dashboard["alerts"] if kind == "alerts" else dashboard["products"])
    normalized_search = (search or "").strip().casefold()
    normalized_branch = (branch_code or "").strip().upper()
    normalized_status = (status or "").strip().upper()

    if normalized_search:
        items = [
            item
            for item in items
            if normalized_search
            in " ".join(
                str(item.get(key) or "")
                for key in (
                    "sku",
                    "size",
                    "description",
                    "brand",
                    "category",
                    "branch_code",
                    "branch_name",
                    "reason",
                    "recommendation",
                )
            ).casefold()
        ]
    if normalized_branch:
        items = [
            item
            for item in items
            if str(item.get("branch_code") or "").upper() == normalized_branch
        ]
    if normalized_status:
        if kind == "alerts":
            if normalized_status == "OUTLET":
                items = [
                    item
                    for item in items
                    if item.get("reason_code")
                    in {"OUTLET_POLICY", "OUTLET_IN_LINE_STORE"}
                ]
            else:
                items = [
                    item
                    for item in items
                    if str(item.get("severity") or "").upper()
                    == normalized_status
                ]
        elif normalized_status == "UNRESOLVED":
            items = [item for item in items if int(item.get("residual_quantity") or 0) > 0]
        elif normalized_status == "ALLOCATED":
            items = [item for item in items if int(item.get("allocated_quantity") or 0) > 0]
        elif normalized_status == "PARTIAL":
            items = [
                item
                for item in items
                if str(item.get("fulfillment_status") or "").upper() == "PARTIAL"
            ]
        elif normalized_status == "OUTLET":
            outlet_keys = {
                (item["branch_code"], item["sku"], item["size"])
                for item in dashboard["alerts"]
                if item.get("reason_code")
                in {"OUTLET_POLICY", "OUTLET_IN_LINE_STORE"}
            }
            items = [
                item
                for item in items
                if (item["branch_code"], item["sku"], item["size"])
                in outlet_keys
            ]

    total = len(items)
    start = (page - 1) * page_size
    page_items = items[start : start + page_size]
    total_pages = ceil(total / page_size) if total else 0
    return {
        "items": page_items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_previous": page > 1 and total > 0,
    }


def _get_products_page(
    db: Session,
    *,
    actor: UserV2,
    batch_id: int | None,
    page: int,
    page_size: int,
    search: str | None,
    branch_code: str | None,
    status: str | None,
) -> dict:
    actor_branch = _actor_branch(db, actor)
    batch = _select_batch(
        db,
        actor=actor,
        branch=actor_branch,
        batch_id=batch_id,
    )
    if batch is None:
        return _page_result([], page=page, page_size=page_size, total=0)
    details = list((batch.analysis_snapshot or {}).get("details", []))
    visible_codes = _visible_branch_codes(
        db,
        actor=actor,
        branch=actor_branch,
        batch=batch,
        details=details,
    )
    items = [item for item in details if item.get("branch") in visible_codes]
    normalized_search = (search or "").strip().casefold()
    if normalized_search:
        items = [
            item
            for item in items
            if normalized_search
            in " ".join(
                str(item.get(key) or "")
                for key in (
                    "sku",
                    "size",
                    "description",
                    "brand",
                    "category",
                    "branch",
                )
            ).casefold()
        ]
    normalized_branch = (branch_code or "").strip().upper()
    if normalized_branch:
        items = [
            item
            for item in items
            if str(item.get("branch") or "").upper() == normalized_branch
        ]
    normalized_status = (status or "").strip().upper()
    if normalized_status == "UNRESOLVED":
        items = [item for item in items if _number(item, "residual_quantity") > 0]
    elif normalized_status == "ALLOCATED":
        items = [item for item in items if _number(item, "allocated_quantity") > 0]
    elif normalized_status == "PARTIAL":
        items = [
            item
            for item in items
            if str(item.get("fulfillment_status") or "").upper() == "PARTIAL"
        ]
    total = len(items)
    start = (page - 1) * page_size
    page_details = items[start : start + page_size]
    branches = {
        item.code: item
        for item in db.query(BranchV2)
        .filter(BranchV2.code.in_(visible_codes))
        .all()
    }
    products = _build_products(
        db,
        batch=batch,
        details=page_details,
        branches=branches,
    )
    return _page_result(products, page=page, page_size=page_size, total=total)


def _page_result(items: list, *, page: int, page_size: int, total: int) -> dict:
    total_pages = ceil(total / page_size) if total else 0
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_previous": page > 1 and total > 0,
    }


def _build_products(
    db: Session,
    *,
    batch: ExcelBatchV2,
    details: list[dict],
    branches: dict[str, BranchV2],
) -> list[dict]:
    skus = {str(item.get("sku") or "") for item in details}
    catalog = {
        row.sku: row
        for row in db.query(ExcelCatalogRowV2)
        .filter(
            ExcelCatalogRowV2.batch_id == batch.id,
            ExcelCatalogRowV2.sku.in_(skus),
        )
        .all()
    }
    recommendation_conditions = [
        and_(
            RecommendationV2.destination_branch == str(item.get("branch") or ""),
            RecommendationV2.sku == str(item.get("sku") or ""),
            RecommendationV2.size == str(item.get("size") or ""),
        )
        for item in details
    ]
    recommendations = (
        db.query(RecommendationV2)
        .filter(
            RecommendationV2.run_id == batch.run_id,
            or_(*recommendation_conditions),
        )
        .all()
        if recommendation_conditions
        else []
    )
    origins: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for row in recommendations:
        origins[(row.destination_branch, row.sku, row.size)].add(
            branches.get(row.origin_branch).name
            if branches.get(row.origin_branch)
            else row.origin_branch
        )
    products = []
    for item in details:
        branch_code = str(item.get("branch") or "")
        branch = branches.get(branch_code)
        sku = str(item.get("sku") or "")
        size = str(item.get("size") or "")
        products.append(
            {
                "key": f"{batch.id}:{branch_code}:{sku}:{size}",
                "branch_code": branch_code,
                "branch_name": branch.name if branch else branch_code,
                "sku": sku,
                "size": size,
                "description": item.get("description") or getattr(catalog.get(sku), "description", None),
                "brand": item.get("brand") or getattr(catalog.get(sku), "brand", None),
                "category": item.get("category") or getattr(catalog.get(sku), "category", None),
                "current_stock": _number(item, "current_stock"),
                "target_stock": _number(item, "target_stock"),
                "needed_quantity": _number(item, "needed_quantity"),
                "allocated_quantity": _number(item, "allocated_quantity"),
                "residual_quantity": _number(item, "residual_quantity"),
                "fulfillment_status": item.get("fulfillment_status", "UNFILLED"),
                "origins": sorted(origins.get((branch_code, sku, size), set())),
            }
        )
    return sorted(
        products,
        key=lambda item: (item["branch_name"], item["sku"], item["size"]),
    )


def _select_batch(
    db: Session,
    *,
    actor: UserV2,
    branch: BranchV2 | None,
    batch_id: int | None,
) -> ExcelBatchV2 | None:
    query = db.query(ExcelBatchV2).filter(
        ExcelBatchV2.status.in_(COMPLETED_STATUSES),
        ExcelBatchV2.run_id.isnot(None),
    )
    if batch_id is not None:
        batch = query.filter(ExcelBatchV2.id == batch_id).first()
        if batch is None:
            raise LookupError("El análisis solicitado no existe")
        if actor.role == UserRole.BRANCH_MANAGER.value:
            _require_distributed_branch_batch(db, batch, branch)
        return batch
    if actor.role == UserRole.BRANCH_MANAGER.value:
        if branch is None:
            raise PermissionError("El encargado no tiene una sucursal asignada")
        candidates = (
            query.filter(ExcelBatchV2.distributed_at.isnot(None))
            .order_by(
                ExcelBatchV2.period_to.desc(),
                ExcelBatchV2.completed_at.desc(),
            )
            .all()
        )
        return next(
            (
                item
                for item in candidates
                if _batch_contains_branch(db, item, branch.code)
            ),
            None,
        )
    if actor.role not in MANAGEMENT_ROLES:
        raise PermissionError(
            "La inteligencia de sucursales está disponible para jefes y encargados"
        )
    return query.order_by(
        ExcelBatchV2.period_to.desc(),
        ExcelBatchV2.completed_at.desc(),
    ).first()


def _actor_branch(db: Session, actor: UserV2) -> BranchV2 | None:
    if actor.role == UserRole.BRANCH_MANAGER.value:
        return db.get(BranchV2, actor.branch_id)
    return None


def _require_distributed_branch_batch(
    db: Session,
    batch: ExcelBatchV2,
    branch: BranchV2 | None,
) -> None:
    if (
        branch is None
        or batch.distributed_at is None
        or not _batch_contains_branch(db, batch, branch.code)
    ):
        raise PermissionError("El análisis no corresponde a tu sucursal")


def _batch_contains_branch(
    db: Session,
    batch: ExcelBatchV2,
    branch_code: str,
) -> bool:
    details = (batch.analysis_snapshot or {}).get("details", [])
    if any(item.get("branch") == branch_code for item in details):
        return True
    return (
        db.query(ExcelSaleRowV2.id)
        .join(BranchV2, BranchV2.id == ExcelSaleRowV2.branch_id)
        .filter(
            ExcelSaleRowV2.batch_id == batch.id,
            BranchV2.code == branch_code,
        )
        .first()
        is not None
    )


def _visible_branch_codes(
    db: Session,
    *,
    actor: UserV2,
    branch: BranchV2 | None,
    batch: ExcelBatchV2,
    details: list[dict],
) -> set[str]:
    if actor.role == UserRole.BRANCH_MANAGER.value:
        return {branch.code} if branch is not None else set()
    sale_codes = {
        code
        for (code,) in (
            db.query(BranchV2.code)
            .join(ExcelSaleRowV2, ExcelSaleRowV2.branch_id == BranchV2.id)
            .filter(ExcelSaleRowV2.batch_id == batch.id)
            .distinct()
            .all()
        )
    }
    return sale_codes | {
        item["branch"] for item in details if item.get("branch")
    }


def _historical_batches(
    db: Session,
    *,
    actor: UserV2,
    branch: BranchV2 | None,
    current: ExcelBatchV2,
) -> list[ExcelBatchV2]:
    query = db.query(ExcelBatchV2).filter(
        ExcelBatchV2.status.in_(COMPLETED_STATUSES),
        ExcelBatchV2.run_id.isnot(None),
        ExcelBatchV2.id != current.id,
        ExcelBatchV2.period_to <= current.period_to,
    )
    if actor.role == UserRole.BRANCH_MANAGER.value:
        query = query.filter(ExcelBatchV2.distributed_at.isnot(None))
    rows = query.order_by(
        ExcelBatchV2.period_to.desc(),
        ExcelBatchV2.completed_at.desc(),
    ).all()
    if branch is None:
        return rows
    return [
        item for item in rows if _batch_contains_branch(db, item, branch.code)
    ]


def _metrics(details: list[dict]) -> dict:
    needed = sum(_number(item, "needed_quantity") for item in details)
    allocated = sum(_number(item, "allocated_quantity") for item in details)
    residual = sum(_number(item, "residual_quantity") for item in details)
    score = 100 if needed == 0 else round(100 * max(needed - residual, 0) / needed)
    return {
        "health_score": min(max(score, 0), 100),
        "health_status": _health_status(score),
        "needs": len(details),
        "needed_units": needed,
        "allocated_units": allocated,
        "unresolved_units": residual,
        "complete_products": sum(
            item.get("fulfillment_status") == "COMPLETE" for item in details
        ),
        "partial_products": sum(
            item.get("fulfillment_status") == "PARTIAL" for item in details
        ),
        "unfilled_products": sum(
            item.get("fulfillment_status") == "UNFILLED" for item in details
        ),
        "outlet_conflicts": sum(
            item.get("fulfillment_status") == "BLOCKED_OUTLET_POLICY"
            for item in details
        ),
    }


def _health_status(score: int) -> str:
    if score >= 90:
        return "HEALTHY"
    if score >= 65:
        return "ATTENTION"
    return "CRITICAL"


def _previous_branch_score(
    db: Session,
    batches: list[ExcelBatchV2],
    branch_code: str,
) -> int | None:
    for batch in batches:
        if not _batch_contains_branch(db, batch, branch_code):
            continue
        details = [
            item
            for item in (batch.analysis_snapshot or {}).get("details", [])
            if item.get("branch") == branch_code
        ]
        return _metrics(details)["health_score"]
    return None


def _trend_points(
    db: Session,
    *,
    actor: UserV2,
    branch: BranchV2 | None,
    batches: list[ExcelBatchV2],
) -> list[dict]:
    points = []
    seen: set[int] = set()
    for batch in batches:
        if batch.id in seen:
            continue
        seen.add(batch.id)
        details = list((batch.analysis_snapshot or {}).get("details", []))
        if actor.role == UserRole.BRANCH_MANAGER.value:
            if branch is None or not _batch_contains_branch(db, batch, branch.code):
                continue
            details = [
                item for item in details if item.get("branch") == branch.code
            ]
        points.append(
            {
                "batch_id": batch.id,
                "period_to": batch.period_to,
                "health_score": _metrics(details)["health_score"],
            }
        )
    return points


def _build_alerts(
    db: Session,
    *,
    batch: ExcelBatchV2,
    details: list[dict],
    branches: dict[str, BranchV2],
) -> list[dict]:
    sales = (
        db.query(ExcelSaleRowV2)
        .filter(ExcelSaleRowV2.batch_id == batch.id)
        .all()
    )
    stocks = (
        db.query(ExcelStockRowV2)
        .filter(ExcelStockRowV2.batch_id == batch.id)
        .all()
    )
    catalog_rows = (
        db.query(ExcelCatalogRowV2)
        .filter(ExcelCatalogRowV2.batch_id == batch.id)
        .all()
    )
    catalog = {row.sku: row for row in catalog_rows}
    branch_codes = {
        item.id: item.code
        for item in db.query(BranchV2).all()
    }
    metadata = {}
    for row in [*stocks, *sales]:
        code = branch_codes.get(row.branch_id)
        if code is None:
            continue
        key = (code, row.sku, row.size)
        current = metadata.setdefault(key, {})
        for field in ("description", "brand", "category"):
            value = getattr(row, field, None)
            if value and not current.get(field):
                current[field] = value
    for sku, row in catalog.items():
        for code in branches:
            current = metadata.setdefault((code, sku, ""), {})
            for field in ("description", "brand", "category"):
                value = getattr(row, field, None)
                if value and not current.get(field):
                    current[field] = value

    stock_by_variant: dict[tuple[str, str], list[ExcelStockRowV2]] = defaultdict(list)
    for row in stocks:
        stock_by_variant[(row.sku, row.size)].append(row)

    alerts = []
    seen: set[str] = set()
    for item in details:
        residual = _number(item, "residual_quantity")
        status = item.get("fulfillment_status", "UNFILLED")
        if residual <= 0 and status != "BLOCKED_OUTLET_POLICY":
            continue
        branch_code = item.get("branch", "")
        key = f"{batch.id}:{branch_code}:{item.get('sku')}:{item.get('size')}"
        seen.add(key)
        network_available = sum(
            max(row.physical_stock - row.reserved_stock - row.outbound_stock, 0)
            for row in stock_by_variant.get(
                (item.get("sku"), item.get("size")),
                [],
            )
            if branch_codes.get(row.branch_id) != branch_code
        )
        reason_code, reason, recommendation = _explanation(
            item,
            network_available=network_available,
        )
        daily_rate = float(item.get("daily_demand_rate") or 0)
        current_stock = _number(item, "current_stock")
        severity = _severity(
            status=status,
            current_stock=current_stock,
            daily_rate=daily_rate,
            residual=residual,
            needed=max(_number(item, "needed_quantity"), 1),
        )
        branch = branches.get(branch_code)
        meta = metadata.get(
            (branch_code, item.get("sku"), item.get("size")),
            {},
        ) or metadata.get((branch_code, item.get("sku"), ""), {})
        alerts.append(
            {
                "key": key,
                "severity": severity,
                "branch_code": branch_code,
                "branch_name": branch.name if branch else branch_code,
                "sku": str(item.get("sku") or ""),
                "size": str(item.get("size") or ""),
                "description": meta.get("description"),
                "brand": item.get("brand") or meta.get("brand"),
                "category": item.get("category") or meta.get("category"),
                "current_stock": current_stock,
                "target_stock": _number(item, "target_stock"),
                "needed_quantity": _number(item, "needed_quantity"),
                "allocated_quantity": _number(item, "allocated_quantity"),
                "residual_quantity": residual,
                "fulfillment_status": status,
                "reason_code": reason_code,
                "reason": reason,
                "recommendation": recommendation,
                "product_segment": item.get("product_segment"),
                "evidence": [
                    f"Stock actual: {current_stock}",
                    f"Objetivo calculado: {_number(item, 'target_stock')}",
                    f"Demanda diaria ponderada: {daily_rate:.2f}",
                    f"Stock operativo en otras sucursales: {network_available}",
                ],
            }
        )

    # AntigÃ¼edad adaptativa: el umbral es el percentil 75 de cada categorÃ­a,
    # no una cantidad fija de dÃ­as. Solo se activa con una muestra suficiente.
    age_samples: dict[str, list[int]] = defaultdict(list)
    for row in catalog_rows:
        if row.days_since_last_sale is not None:
            age_samples[row.category or "SIN_CATEGORIA"].append(row.days_since_last_sale)
    age_thresholds = {
        category: _percentile(values, 0.75)
        for category, values in age_samples.items()
        if len(values) >= 4
    }
    stock_by_branch_sku: dict[tuple[str, str], int] = defaultdict(int)
    for row in stocks:
        code = branch_codes.get(row.branch_id)
        if code in branches:
            stock_by_branch_sku[(code, row.sku)] += max(row.physical_stock, 0)
    for (branch_code, sku), physical_stock in stock_by_branch_sku.items():
        catalog_row = catalog.get(sku)
        if catalog_row is None or catalog_row.days_since_last_sale is None or physical_stock <= 0:
            continue
        category = catalog_row.category or "SIN_CATEGORIA"
        threshold = age_thresholds.get(category)
        if threshold is None or catalog_row.days_since_last_sale < threshold:
            continue
        branch = branches[branch_code]
        alerts.append(
            {
                "key": f"{batch.id}:{branch_code}:{sku}:LOW_ROTATION",
                "severity": "WARNING",
                "branch_code": branch_code,
                "branch_name": branch.name,
                "sku": sku,
                "size": "",
                "description": catalog_row.description,
                "brand": catalog_row.brand,
                "category": catalog_row.category,
                "current_stock": physical_stock,
                "target_stock": 0,
                "needed_quantity": 0,
                "allocated_quantity": 0,
                "residual_quantity": 0,
                "fulfillment_status": "LOW_ROTATION",
                "reason_code": "LOW_ROTATION",
                "reason": "La antigÃ¼edad sin venta estÃ¡ en el cuartil superior de su categorÃ­a.",
                "recommendation": "Comparar demanda entre sucursales y priorizar traslado, promociÃ³n u outlet.",
                "product_segment": None,
                "evidence": [
                    f"DÃ­as desde Ãºltima venta: {catalog_row.days_since_last_sale}",
                    f"Umbral adaptativo de {category}: {threshold}",
                    f"Stock fÃ­sico: {physical_stock}",
                ],
            }
        )

    # Detecta productos marcados explícitamente como outlet que permanecen
    # con stock en una sucursal de línea, aunque no hayan generado necesidad.
    for row in stocks:
        branch_code = branch_codes.get(row.branch_id)
        branch = branches.get(branch_code or "")
        if (
            branch is None
            or branch.is_outlet
            or row.physical_stock <= 0
            or not _is_explicit_outlet(row.group_1, row.group_2)
        ):
            continue
        key = f"{batch.id}:{branch.code}:{row.sku}:{row.size}"
        if key in seen:
            continue
        meta = metadata.get((branch.code, row.sku, row.size), {}) or metadata.get(
            (branch.code, row.sku, ""), {}
        )
        alerts.append(
            {
                "key": key,
                "severity": "WARNING",
                "branch_code": branch.code,
                "branch_name": branch.name,
                "sku": row.sku,
                "size": row.size,
                "description": meta.get("description"),
                "brand": row.brand or meta.get("brand"),
                "category": row.category or meta.get("category"),
                "current_stock": row.physical_stock,
                "target_stock": row.physical_stock,
                "needed_quantity": 0,
                "allocated_quantity": 0,
                "residual_quantity": 0,
                "fulfillment_status": "OUTLET_IN_LINE_STORE",
                "reason_code": "OUTLET_IN_LINE_STORE",
                "reason": (
                    "El archivo clasifica el producto como outlet, pero tiene "
                    "stock en una sucursal de línea."
                ),
                "recommendation": (
                    "Comparar su demanda con los outlets y priorizar un traslado "
                    "al outlet de mayor rotación antes de volver a reponerlo."
                ),
                "product_segment": "OUTLET",
                "evidence": [
                    f"Stock físico en {branch.name}: {row.physical_stock}",
                    f"Grupo 1: {row.group_1 or 'sin dato'}",
                    f"Grupo 2: {row.group_2 or 'sin dato'}",
                ],
            }
        )
    if catalog_rows:
        missing_master: dict[tuple[str, str], int] = defaultdict(int)
        for row in sales:
            code = branch_codes.get(row.branch_id)
            if code in branches and row.sku not in catalog:
                missing_master[(code, row.sku)] += max(row.units_sold, 0)
        for (branch_code, sku), units in missing_master.items():
            branch = branches[branch_code]
            alerts.append(
                {
                    "key": f"{batch.id}:{branch_code}:{sku}:MISSING_MASTER",
                    "severity": "WARNING",
                    "branch_code": branch_code,
                    "branch_name": branch.name,
                    "sku": sku,
                    "size": "",
                    "description": None,
                    "brand": None,
                    "category": None,
                    "current_stock": 0,
                    "target_stock": 0,
                    "needed_quantity": 0,
                    "allocated_quantity": 0,
                    "residual_quantity": 0,
                    "fulfillment_status": "MISSING_MASTER",
                    "reason_code": "MISSING_MASTER",
                    "reason": "El producto vendido no tiene coincidencia en el maestro cargado.",
                    "recommendation": "Verificar CODIGO/ARTICULO en TS antes de decidir.",
                    "product_segment": None,
                    "evidence": [f"Unidades netas vendidas: {units}"],
                }
            )

    order = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}
    alerts.sort(
        key=lambda item: (
            order.get(item["severity"], 3),
            -item["residual_quantity"],
            item["branch_name"],
            item["sku"],
        )
    )
    return alerts


def _percentile(values: list[int], ratio: float) -> int:
    ordered = sorted(values)
    index = round((len(ordered) - 1) * ratio)
    return ordered[min(max(index, 0), len(ordered) - 1)]


def _explanation(item: dict, *, network_available: int) -> tuple[str, str, str]:
    status = item.get("fulfillment_status")
    daily_rate = float(item.get("daily_demand_rate") or 0)
    if status == "BLOCKED_OUTLET_POLICY":
        return (
            "OUTLET_POLICY",
            "El producto está marcado como outlet y la sucursal de destino es de línea.",
            (
                "No reponerlo como producto de línea. Revisar su traslado a un outlet "
                "con demanda antes del próximo flete."
            ),
        )
    if status == "PARTIAL":
        return (
            "INSUFFICIENT_NETWORK_STOCK",
            "La red pudo cubrir sólo una parte de la necesidad calculada.",
            (
                "Enviar ahora lo asignado y volver a evaluar el faltante en el próximo "
                "corte de stock."
            ),
        )
    if network_available <= 0:
        if daily_rate >= 0.5:
            recommendation = (
                "No hay unidades para donar y la demanda es alta. Priorizar una compra "
                "o el próximo ingreso de mercadería para esta variante."
            )
        else:
            recommendation = (
                "No hay unidades para donar y la demanda es baja. Monitorear el próximo "
                "corte antes de generar una compra excepcional."
            )
        return (
            "NO_NETWORK_STOCK",
            "Ninguna otra ubicación tiene stock operativo disponible para donar.",
            recommendation,
        )
    return (
        "STOCK_NOT_TRANSFERABLE",
        (
            "Existe stock en la red, pero no quedó transferible por reservas mínimas "
            "o por la regla anti ida y vuelta."
        ),
        (
            "Revisar reservas y transferencias recientes. Aplicar una excepción manual "
            "sólo si la prioridad de demanda justifica vaciar al donante."
        ),
    )


def _severity(
    *,
    status: str,
    current_stock: int,
    daily_rate: float,
    residual: int,
    needed: int,
) -> str:
    if current_stock == 0 and daily_rate >= 0.5:
        return "CRITICAL"
    if status == "BLOCKED_OUTLET_POLICY":
        return "WARNING"
    if current_stock == 0 or residual / needed >= 0.75:
        return "WARNING"
    return "INFO"


def _is_explicit_outlet(group_1: str | None, group_2: str | None) -> bool:
    for value in (group_1, group_2):
        if not value:
            continue
        normalized = "".join(
            character
            for character in unicodedata.normalize("NFD", value.upper())
            if unicodedata.category(character) != "Mn"
        )
        if value.strip() == "%%%" or "OUTLET" in normalized:
            return True
    return False


def _number(item: dict, key: str) -> int:
    try:
        return max(int(item.get(key) or 0), 0)
    except (TypeError, ValueError):
        return 0


def _empty_dashboard(scope: str) -> dict:
    return {
        "scope": scope,
        "batch": None,
        "metrics": {
            "health_score": 100,
            "health_status": "NO_DATA",
            "needs": 0,
            "needed_units": 0,
            "allocated_units": 0,
            "unresolved_units": 0,
            "complete_products": 0,
            "partial_products": 0,
            "unfilled_products": 0,
            "outlet_conflicts": 0,
        },
        "previous_health_score": None,
        "trend_delta": None,
        "trend": [],
        "branches": [],
        "alerts": [],
        "products": [],
    }
