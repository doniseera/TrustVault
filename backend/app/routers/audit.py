from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import authorize_document_access, get_current_user
from app.models import AuditLog, Document, User
from app.schemas import AuditLogOut

router = APIRouter(tags=["audit"])


@router.get("/api/documents/{document_id}/audit", response_model=list[AuditLogOut])
def get_document_audit_logs(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    ctx = authorize_document_access(
        db,
        document_id=document_id,
        user=current_user,
        action="audit_view",
        require_owner=True,
    )

    logs = (
        db.query(AuditLog)
        .filter(AuditLog.document_id == ctx.document.id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .all()
    )
    return [AuditLogOut.model_validate(entry) for entry in logs]


@router.get("/api/audit", response_model=list[AuditLogOut])
def get_owner_audit_logs(
    document_id: int | None = Query(default=None, ge=1),
    result: Literal["allowed", "denied"] | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    if document_id is not None:
        authorize_document_access(
            db,
            document_id=document_id,
            user=current_user,
            action="audit_view",
            require_owner=True,
        )

    owned_doc_ids_query = db.query(Document.id).filter(
        Document.owner_id == current_user.id
    )

    query = db.query(AuditLog).filter(
        (AuditLog.owner_id == current_user.id)
        | (AuditLog.document_id.in_(owned_doc_ids_query))
    )

    if document_id is not None:
        query = query.filter(AuditLog.document_id == document_id)
    if result is not None:
        query = query.filter(AuditLog.result == result)

    logs = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(limit)
        .all()
    )
    return [AuditLogOut.model_validate(entry) for entry in logs]
