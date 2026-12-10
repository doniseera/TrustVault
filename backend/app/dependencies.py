from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth import decode_access_token
from app.database import get_db
from app.models import Document, Share, User
from app.services.audit import record_audit_event

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class DocumentAccessContext:
    document: Document
    permission: str  # "owner" | "view" | "download"
    share: Share | None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate the current user exclusively from the verified JWT bearer token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token subject.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def authorize_document_access(
    db: Session,
    *,
    document_id: int,
    user: User,
    action: str,
    require_owner: bool = False,
    require_download: bool = False,
) -> DocumentAccessContext:
    """
    Centralized server-side authorization check queried fresh from the database.
    Logs every denied access attempt in the audit log.
    """
    document = db.query(Document).filter(Document.id == document_id).first()
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    if document.owner_id == user.id:
        return DocumentAccessContext(
            document=document, permission="owner", share=None
        )

    if require_owner:
        record_audit_event(
            db,
            action=action,
            result="denied",
            actor=user,
            document=document,
            reason="Only the document owner is authorized to perform this action.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the document owner can perform this action.",
        )

    # Always query current share status directly from the database so revocations
    # take effect immediately on the very next request.
    active_share = (
        db.query(Share)
        .filter(
            Share.document_id == document.id,
            Share.recipient_id == user.id,
            Share.is_revoked.is_(False),
        )
        .first()
    )

    if active_share is None:
        prior_revoked = (
            db.query(Share)
            .filter(
                Share.document_id == document.id,
                Share.recipient_id == user.id,
                Share.is_revoked.is_(True),
            )
            .first()
        )
        reason = (
            "Share access was revoked."
            if prior_revoked is not None
            else "User does not have an active share for this document."
        )
        record_audit_event(
            db,
            action=action,
            result="denied",
            actor=user,
            document=document,
            reason=reason,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this document.",
        )

    if require_download and active_share.permission != "download":
        record_audit_event(
            db,
            action=action,
            result="denied",
            actor=user,
            document=document,
            reason="View-only permission does not permit downloading the original file.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="View-only access does not allow downloading this document.",
        )

    return DocumentAccessContext(
        document=document, permission=active_share.permission, share=active_share
    )
