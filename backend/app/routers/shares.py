from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import authorize_document_access, get_current_user
from app.models import Share, User, utcnow
from app.routers.documents import serialize_share
from app.schemas import ShareCreateRequest, ShareOut, ShareUpdateRequest
from app.services.audit import record_audit_event

router = APIRouter(prefix="/api/documents", tags=["shares"])


@router.get("/{document_id}/shares", response_model=list[ShareOut])
def list_shares(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ShareOut]:
    ctx = authorize_document_access(
        db,
        document_id=document_id,
        user=current_user,
        action="share_list",
        require_owner=True,
    )

    shares = (
        db.query(Share)
        .options(joinedload(Share.recipient))
        .filter(Share.document_id == ctx.document.id)
        .order_by(Share.is_revoked.asc(), Share.created_at.desc())
        .all()
    )
    return [serialize_share(s) for s in shares]


@router.post(
    "/{document_id}/shares",
    response_model=ShareOut,
    status_code=status.HTTP_201_CREATED,
)
def create_share(
    document_id: int,
    payload: ShareCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShareOut:
    ctx = authorize_document_access(
        db,
        document_id=document_id,
        user=current_user,
        action="share_create",
        require_owner=True,
    )

    recipient: User | None = None
    if payload.recipient_id is not None:
        recipient = db.query(User).filter(User.id == payload.recipient_id).first()
    elif payload.recipient_email is not None:
        normalized_email = payload.recipient_email.strip().lower()
        recipient = db.query(User).filter(User.email == normalized_email).first()

    if recipient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipient user not found.",
        )

    if recipient.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You already own this document and cannot share it with yourself.",
        )

    existing_share = (
        db.query(Share)
        .options(joinedload(Share.recipient))
        .filter(
            Share.document_id == ctx.document.id,
            Share.recipient_id == recipient.id,
        )
        .first()
    )

    if existing_share is not None:
        was_revoked = existing_share.is_revoked
        existing_share.permission = payload.permission
        existing_share.is_revoked = False
        existing_share.revoked_at = None
        existing_share.granted_by_id = current_user.id
        db.commit()
        db.refresh(existing_share)

        action_name = "share_create" if was_revoked else "share_update"
        record_audit_event(
            db,
            action=action_name,
            result="allowed",
            actor=current_user,
            document=ctx.document,
            reason=(
                f"Granted '{payload.permission}' access to {recipient.email}."
                if was_revoked
                else f"Updated share permission for {recipient.email} to '{payload.permission}'."
            ),
        )
        return serialize_share(existing_share)

    share = Share(
        document_id=ctx.document.id,
        recipient_id=recipient.id,
        granted_by_id=current_user.id,
        permission=payload.permission,
        is_revoked=False,
    )
    db.add(share)
    db.commit()
    db.refresh(share)

    # Ensure recipient relationship is loaded for serialization
    share = (
        db.query(Share)
        .options(joinedload(Share.recipient))
        .filter(Share.id == share.id)
        .one()
    )

    record_audit_event(
        db,
        action="share_create",
        result="allowed",
        actor=current_user,
        document=ctx.document,
        reason=f"Shared with {recipient.email} ({payload.permission}).",
    )
    return serialize_share(share)


@router.patch("/{document_id}/shares/{share_id}", response_model=ShareOut)
def update_share(
    document_id: int,
    share_id: int,
    payload: ShareUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShareOut:
    ctx = authorize_document_access(
        db,
        document_id=document_id,
        user=current_user,
        action="share_update",
        require_owner=True,
    )

    share = (
        db.query(Share)
        .options(joinedload(Share.recipient))
        .filter(Share.id == share_id, Share.document_id == ctx.document.id)
        .first()
    )
    if share is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Share record not found.",
        )

    if share.is_revoked:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot update a revoked share. Grant a new share instead.",
        )

    old_permission = share.permission
    share.permission = payload.permission
    db.commit()
    db.refresh(share)

    record_audit_event(
        db,
        action="share_update",
        result="allowed",
        actor=current_user,
        document=ctx.document,
        reason=(
            f"Changed {share.recipient.email} permission from "
            f"'{old_permission}' to '{payload.permission}'."
        ),
    )
    return serialize_share(share)


def _revoke_share_impl(
    document_id: int,
    share_id: int,
    current_user: User,
    db: Session,
) -> ShareOut:
    ctx = authorize_document_access(
        db,
        document_id=document_id,
        user=current_user,
        action="share_revoke",
        require_owner=True,
    )

    share = (
        db.query(Share)
        .options(joinedload(Share.recipient))
        .filter(Share.id == share_id, Share.document_id == ctx.document.id)
        .first()
    )
    if share is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Share record not found.",
        )

    if not share.is_revoked:
        share.is_revoked = True
        share.revoked_at = utcnow()
        db.commit()
        db.refresh(share)

        record_audit_event(
            db,
            action="share_revoke",
            result="allowed",
            actor=current_user,
            document=ctx.document,
            reason=f"Revoked access for {share.recipient.email}.",
        )

    return serialize_share(share)


@router.delete("/{document_id}/shares/{share_id}", response_model=ShareOut)
def revoke_share(
    document_id: int,
    share_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShareOut:
    return _revoke_share_impl(document_id, share_id, current_user, db)


@router.post("/{document_id}/shares/{share_id}/revoke", response_model=ShareOut)
def revoke_share_post(
    document_id: int,
    share_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShareOut:
    return _revoke_share_impl(document_id, share_id, current_user, db)
