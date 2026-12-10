from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.dependencies import authorize_document_access, get_current_user
from app.models import Document, Share, User
from app.schemas import (
    DocumentDetailOut,
    DocumentListResponse,
    DocumentOut,
    PreviewResponse,
    ShareOut,
)
from app.services.audit import record_audit_event
from app.services.storage import (
    INLINE_BINARY_PREVIEW_EXTENSIONS,
    TEXT_PREVIEW_EXTENSIONS,
    delete_private_file,
    resolve_private_file_path,
    save_private_upload,
)

router = APIRouter(prefix="/api/documents", tags=["documents"])

MAX_TEXT_PREVIEW_BYTES = 512 * 1024


def serialize_share(share: Share) -> ShareOut:
    return ShareOut(
        id=share.id,
        document_id=share.document_id,
        recipient_id=share.recipient_id,
        recipient_name=share.recipient.full_name,
        recipient_email=share.recipient.email,
        permission=share.permission,  # type: ignore[arg-type]
        is_revoked=share.is_revoked,
        created_at=share.created_at,
        updated_at=share.updated_at,
        revoked_at=share.revoked_at,
    )


def serialize_document(
    document: Document, permission: str, active_share_count: int = 0
) -> DocumentOut:
    return DocumentOut(
        id=document.id,
        title=document.title,
        description=document.description,
        original_filename=document.original_filename,
        content_type=document.content_type,
        file_size=document.file_size,
        sha256_hash=document.sha256_hash,
        owner_id=document.owner_id,
        owner_name=document.owner.full_name,
        owner_email=document.owner.email,
        permission=permission,  # type: ignore[arg-type]
        can_preview=True,
        can_download=permission in ("owner", "download"),
        can_manage_shares=permission == "owner",
        active_share_count=active_share_count if permission == "owner" else 0,
        created_at=document.created_at,
    )


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(None),
    description: str | None = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentOut:
    settings = get_settings()
    stored = await save_private_upload(
        file, settings.upload_dir, settings.max_upload_size_bytes
    )

    clean_title = (title or "").strip() or stored.original_filename
    clean_description = (description or "").strip() or None

    document = Document(
        owner_id=current_user.id,
        title=clean_title[:255],
        description=clean_description,
        original_filename=stored.original_filename,
        storage_filename=stored.storage_filename,
        content_type=stored.content_type,
        file_size=stored.file_size,
        sha256_hash=stored.sha256_hash,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    record_audit_event(
        db,
        action="document_upload",
        result="allowed",
        actor=current_user,
        document=document,
        reason=f"Uploaded '{document.original_filename}' ({document.file_size} bytes).",
    )

    return serialize_document(document, permission="owner", active_share_count=0)


@router.get("", response_model=DocumentListResponse)
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    owned_docs = (
        db.query(Document)
        .options(joinedload(Document.owner))
        .filter(Document.owner_id == current_user.id)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .all()
    )

    share_counts = dict(
        db.query(Share.document_id, func.count(Share.id))
        .filter(Share.is_revoked.is_(False))
        .group_by(Share.document_id)
        .all()
    )

    owned_out = [
        serialize_document(
            doc, permission="owner", active_share_count=share_counts.get(doc.id, 0)
        )
        for doc in owned_docs
    ]

    active_shares = (
        db.query(Share)
        .options(joinedload(Share.document).joinedload(Document.owner))
        .filter(
            Share.recipient_id == current_user.id,
            Share.is_revoked.is_(False),
        )
        .order_by(Share.created_at.desc(), Share.id.desc())
        .all()
    )

    shared_out = [
        serialize_document(share.document, permission=share.permission)
        for share in active_shares
        if share.document is not None
    ]

    return DocumentListResponse(owned=owned_out, shared_with_me=shared_out)


@router.get("/{document_id}", response_model=DocumentDetailOut)
def get_document_detail(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentDetailOut:
    ctx = authorize_document_access(
        db,
        document_id=document_id,
        user=current_user,
        action="document_view",
    )

    record_audit_event(
        db,
        action="document_view",
        result="allowed",
        actor=current_user,
        document=ctx.document,
        reason=f"Viewed metadata with '{ctx.permission}' access.",
    )

    shares_out: list[ShareOut] | None = None
    active_count = 0
    if ctx.permission == "owner":
        shares = (
            db.query(Share)
            .options(joinedload(Share.recipient))
            .filter(Share.document_id == ctx.document.id)
            .order_by(Share.is_revoked.asc(), Share.created_at.desc())
            .all()
        )
        shares_out = [serialize_share(s) for s in shares]
        active_count = sum(1 for s in shares if not s.is_revoked)

    base = serialize_document(
        ctx.document, permission=ctx.permission, active_share_count=active_count
    )
    return DocumentDetailOut(**base.model_dump(), shares=shares_out)


@router.get("/{document_id}/preview")
def preview_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ctx = authorize_document_access(
        db,
        document_id=document_id,
        user=current_user,
        action="document_preview",
    )

    settings = get_settings()
    file_path = resolve_private_file_path(
        ctx.document.storage_filename, settings.upload_dir
    )
    ext = Path(ctx.document.original_filename).suffix.lower()

    if ext in TEXT_PREVIEW_EXTENSIONS:
        raw_bytes = file_path.read_bytes()
        truncated = len(raw_bytes) > MAX_TEXT_PREVIEW_BYTES
        text_content = raw_bytes[:MAX_TEXT_PREVIEW_BYTES].decode(
            "utf-8", errors="replace"
        )
        record_audit_event(
            db,
            action="document_preview",
            result="allowed",
            actor=current_user,
            document=ctx.document,
            reason=f"Previewed text content with '{ctx.permission}' access.",
        )
        return PreviewResponse(
            document_id=ctx.document.id,
            original_filename=ctx.document.original_filename,
            content_type=ctx.document.content_type,
            preview_type="text",
            content=text_content,
            message=(
                "Preview truncated to 512 KB." if truncated else None
            ),
        )

    if ext in INLINE_BINARY_PREVIEW_EXTENSIONS:
        record_audit_event(
            db,
            action="document_preview",
            result="allowed",
            actor=current_user,
            document=ctx.document,
            reason=f"Previewed inline file with '{ctx.permission}' access.",
        )
        return Response(
            content=file_path.read_bytes(),
            media_type=ctx.document.content_type,
            headers={
                "Content-Disposition": "inline",
                "Cache-Control": "no-store, no-cache, must-revalidate",
                "X-Content-Type-Options": "nosniff",
            },
        )

    record_audit_event(
        db,
        action="document_preview",
        result="allowed",
        actor=current_user,
        document=ctx.document,
        reason=f"Requested preview metadata for non-renderable format ({ext}).",
    )
    return PreviewResponse(
        document_id=ctx.document.id,
        original_filename=ctx.document.original_filename,
        content_type=ctx.document.content_type,
        preview_type="metadata",
        content=None,
        message=(
            "Inline preview is not supported for this document format. "
            "Download permission is required to open the original file."
        ),
    )


@router.get("/{document_id}/download")
def download_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    ctx = authorize_document_access(
        db,
        document_id=document_id,
        user=current_user,
        action="document_download",
        require_download=True,
    )

    settings = get_settings()
    file_path = resolve_private_file_path(
        ctx.document.storage_filename, settings.upload_dir
    )

    record_audit_event(
        db,
        action="document_download",
        result="allowed",
        actor=current_user,
        document=ctx.document,
        reason=f"Downloaded file with '{ctx.permission}' access.",
    )

    return FileResponse(
        path=file_path,
        filename=ctx.document.original_filename,
        media_type=ctx.document.content_type,
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    ctx = authorize_document_access(
        db,
        document_id=document_id,
        user=current_user,
        action="document_delete",
        require_owner=True,
    )

    settings = get_settings()
    doc_title = ctx.document.title
    storage_filename = ctx.document.storage_filename

    db.delete(ctx.document)
    db.commit()

    delete_private_file(storage_filename, settings.upload_dir)

    record_audit_event(
        db,
        action="document_delete",
        result="allowed",
        actor=current_user,
        owner_id=current_user.id,
        document_title=doc_title,
        reason=f"Owner deleted document '{doc_title}'.",
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
