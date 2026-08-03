from datetime import datetime

from sqlalchemy.orm import joinedload

from app.db.database import SessionLocal

from app.db.models.f8_draft_model import (
    F8Draft,
    F8DraftRow
)


def create_f8_draft(
    execution_id,
    rows,
    initial_report=None
):

    db = SessionLocal()

    try:

        existing = db.query(
            F8Draft
        ).filter(
            F8Draft.execution_id == execution_id
        ).first()

        if existing is not None:
            db.delete(
                existing
            )
            db.commit()

        draft = F8Draft(
            execution_id=execution_id,
            status="DRAFT",
            initial_report=str(initial_report) if initial_report else None
        )

        db.add(
            draft
        )

        db.flush()

        for index, row in enumerate(
            rows or [],
            start=1
        ):

            db.add(
                F8DraftRow(
                    draft_id=draft.id,
                    row_order=index,
                    origin=row.get("ORIGEN", ""),
                    brand=row.get("MARCA", ""),
                    code=row.get("CODIGO", ""),
                    article=row.get("ARTICULO", ""),
                    description=row.get("DESCRIPCION", ""),
                    destination=row.get("DESTINO", ""),
                    size=str(row.get("TALLE", "")),
                    quantity=int(row.get("CANTIDAD", 0) or 0)
                )
            )

        db.commit()

        db.refresh(
            draft
        )

        return get_f8_draft_by_id(
            draft.id
        )

    finally:

        db.close()


def get_f8_drafts(
    limit=50
):

    db = SessionLocal()

    try:

        return db.query(
            F8Draft
        ).options(
            joinedload(F8Draft.rows)
        ).order_by(
            F8Draft.created_at.desc()
        ).limit(
            limit
        ).all()

    finally:

        db.close()


def get_latest_f8_draft():

    db = SessionLocal()

    try:

        return db.query(
            F8Draft
        ).options(
            joinedload(F8Draft.rows)
        ).order_by(
            F8Draft.created_at.desc()
        ).first()

    finally:

        db.close()


def get_f8_draft_by_id(
    draft_id
):

    db = SessionLocal()

    try:

        return db.query(
            F8Draft
        ).options(
            joinedload(F8Draft.rows)
        ).filter(
            F8Draft.id == draft_id
        ).first()

    finally:

        db.close()


def get_f8_draft_by_execution_id(
    execution_id
):

    db = SessionLocal()

    try:

        return db.query(
            F8Draft
        ).options(
            joinedload(F8Draft.rows)
        ).filter(
            F8Draft.execution_id == execution_id
        ).first()

    finally:

        db.close()


def add_f8_draft_row(
    draft_id,
    data
):

    db = SessionLocal()

    try:

        draft = db.query(
            F8Draft
        ).filter(
            F8Draft.id == draft_id
        ).first()

        if draft is None:
            return None

        if draft.status == "CONFIRMED":
            raise ValueError(
                "No se puede editar un F8 confirmado"
            )

        max_order = db.query(
            F8DraftRow
        ).filter(
            F8DraftRow.draft_id == draft_id
        ).count()

        row = F8DraftRow(
            draft_id=draft_id,
            row_order=data.get("row_order") or max_order + 1,
            origin=data.get("origin", ""),
            brand=data.get("brand", ""),
            code=data.get("code", ""),
            article=data.get("article", ""),
            description=data.get("description", ""),
            destination=data.get("destination", ""),
            size=str(data.get("size", "")),
            quantity=int(data.get("quantity", 0) or 0)
        )

        db.add(
            row
        )

        draft.updated_at = datetime.utcnow()

        db.commit()

        return get_f8_draft_by_id(
            draft_id
        )

    finally:

        db.close()


def update_f8_draft_row(
    draft_id,
    row_id,
    data
):

    db = SessionLocal()

    try:

        draft = db.query(
            F8Draft
        ).filter(
            F8Draft.id == draft_id
        ).first()

        if draft is None:
            return None

        if draft.status == "CONFIRMED":
            raise ValueError(
                "No se puede editar un F8 confirmado"
            )

        row = db.query(
            F8DraftRow
        ).filter(
            F8DraftRow.id == row_id,
            F8DraftRow.draft_id == draft_id
        ).first()

        if row is None:
            return None

        for field in [
            "origin",
            "brand",
            "code",
            "article",
            "description",
            "destination",
            "size",
            "quantity",
            "row_order"
        ]:

            if field in data and data[field] is not None:
                setattr(
                    row,
                    field,
                    data[field]
                )

        row.updated_at = datetime.utcnow()
        draft.updated_at = datetime.utcnow()

        db.commit()

        return get_f8_draft_by_id(
            draft_id
        )

    finally:

        db.close()


def delete_f8_draft_row(
    draft_id,
    row_id
):

    db = SessionLocal()

    try:

        draft = db.query(
            F8Draft
        ).filter(
            F8Draft.id == draft_id
        ).first()

        if draft is None:
            return None

        if draft.status == "CONFIRMED":
            raise ValueError(
                "No se puede editar un F8 confirmado"
            )

        row = db.query(
            F8DraftRow
        ).filter(
            F8DraftRow.id == row_id,
            F8DraftRow.draft_id == draft_id
        ).first()

        if row is None:
            return None

        db.delete(
            row
        )

        draft.updated_at = datetime.utcnow()

        db.commit()

        return get_f8_draft_by_id(
            draft_id
        )

    finally:

        db.close()


def confirm_f8_draft(
    draft_id,
    final_report
):

    db = SessionLocal()

    try:

        draft = db.query(
            F8Draft
        ).filter(
            F8Draft.id == draft_id
        ).first()

        if draft is None:
            return None

        draft.status = "CONFIRMED"
        draft.final_report = str(
            final_report
        )
        draft.confirmed_at = datetime.utcnow()
        draft.updated_at = datetime.utcnow()

        db.commit()

        return get_f8_draft_by_id(
            draft_id
        )

    finally:

        db.close()