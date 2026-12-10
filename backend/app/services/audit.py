from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditLog, Document, User


def record_audit_event(
    db: Session,
    *,
    action: str,
    result: str,
    actor: User | None = None,
    document: Document | None = None,
    document_id: int | None = None,
    owner_id: int | None = None,
    document_title: str | None = None,
    reason: str | None = None,
) -> AuditLog:
    """Persist a security audit event for allowed or denied document operations."""
    resolved_owner_id = (
        owner_id
        if owner_id is not None
        else (document.owner_id if document is not None else None)
    )
    entry = AuditLog(
        document_id=document.id if document is not None else document_id,
        owner_id=resolved_owner_id,
        document_title=document.title if document is not None else document_title,
        actor_id=actor.id if actor is not None else None,
        actor_email=actor.email if actor is not None else None,
        action=action,
        result=result,
        reason=reason,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
