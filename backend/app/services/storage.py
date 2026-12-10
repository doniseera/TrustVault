from __future__ import annotations

import hashlib
import mimetypes
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".txt",
    ".md",
    ".csv",
    ".json",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
}

TEXT_PREVIEW_EXTENSIONS = {".txt", ".md", ".csv", ".json"}
INLINE_BINARY_PREVIEW_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}

DANGEROUS_EXTENSIONS = {
    ".exe",
    ".dll",
    ".bat",
    ".cmd",
    ".ps1",
    ".sh",
    ".vbs",
    ".js",
    ".mjs",
    ".html",
    ".htm",
    ".svg",
    ".php",
    ".py",
    ".rb",
    ".pl",
    ".jar",
    ".msi",
}

WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *{f"COM{i}" for i in range(1, 10)},
    *{f"LPT{i}" for i in range(1, 10)},
}

CHUNK_SIZE = 64 * 1024


@dataclass(frozen=True)
class StoredFileResult:
    original_filename: str
    storage_filename: str
    content_type: str
    file_size: int
    sha256_hash: str


def validate_and_sanitize_filename(raw_filename: str | None) -> tuple[str, str]:
    """Validate an uploaded filename and reject path traversal or unsafe types."""
    if not raw_filename or not raw_filename.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid filename is required.",
        )

    if "\x00" in raw_filename or any(ord(ch) < 32 for ch in raw_filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename contains invalid control characters.",
        )

    if "/" in raw_filename or "\\" in raw_filename or ".." in raw_filename or ":" in raw_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsafe filename or path traversal detected.",
        )

    cleaned = raw_filename.strip().rstrip(".")
    if not cleaned or cleaned in {".", ".."} or len(cleaned) > 255:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
        )

    path_obj = Path(cleaned)
    stem_upper = path_obj.stem.upper()
    if stem_upper in WINDOWS_RESERVED_NAMES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename uses a reserved system name.",
        )

    ext = path_obj.suffix.lower()
    if ext in DANGEROUS_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type '{ext}' is not permitted for security reasons.",
        )
    if ext not in ALLOWED_EXTENSIONS:
        supported = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext or 'none'}'. Allowed extensions: {supported}",
        )

    return cleaned, ext


async def save_private_upload(
    upload_file: UploadFile, upload_dir: Path, max_bytes: int
) -> StoredFileResult:
    """Save an uploaded file into private storage using a server-generated filename."""
    original_filename, ext = validate_and_sanitize_filename(upload_file.filename)

    upload_dir_resolved = upload_dir.resolve()
    upload_dir_resolved.mkdir(parents=True, exist_ok=True)

    storage_filename = f"{uuid.uuid4().hex}{ext}"
    target_path = (upload_dir_resolved / storage_filename).resolve()
    if not target_path.is_relative_to(upload_dir_resolved):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid storage destination.",
        )

    total_bytes = 0
    digest = hashlib.sha256()

    try:
        with target_path.open("wb") as out_file:
            while True:
                chunk = await upload_file.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    out_file.close()
                    target_path.unlink(missing_ok=True)
                    max_mb = max(1, max_bytes // (1024 * 1024))
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=f"File exceeds the maximum allowed size of {max_mb} MB.",
                    )
                digest.update(chunk)
                out_file.write(chunk)
    except HTTPException:
        raise
    except OSError as exc:
        target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to store uploaded document securely.",
        ) from exc

    if total_bytes == 0:
        target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file cannot be empty.",
        )

    guessed_type, _ = mimetypes.guess_type(original_filename)
    content_type = (
        upload_file.content_type
        if upload_file.content_type
        and upload_file.content_type != "application/octet-stream"
        else (guessed_type or "application/octet-stream")
    )

    return StoredFileResult(
        original_filename=original_filename,
        storage_filename=storage_filename,
        content_type=content_type,
        file_size=total_bytes,
        sha256_hash=digest.hexdigest(),
    )


def resolve_private_file_path(storage_filename: str, upload_dir: Path) -> Path:
    """Resolve a stored file path safely within the private upload directory."""
    if (
        not storage_filename
        or "/" in storage_filename
        or "\\" in storage_filename
        or ".." in storage_filename
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid stored file reference.",
        )

    upload_dir_resolved = upload_dir.resolve()
    target_path = (upload_dir_resolved / storage_filename).resolve()
    if not target_path.is_relative_to(upload_dir_resolved) or not target_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document file could not be located in private storage.",
        )
    return target_path


def delete_private_file(storage_filename: str, upload_dir: Path) -> None:
    """Delete a stored file from the private upload directory if it exists."""
    if not storage_filename or "/" in storage_filename or "\\" in storage_filename or ".." in storage_filename:
        return
    upload_dir_resolved = upload_dir.resolve()
    target_path = (upload_dir_resolved / storage_filename).resolve()
    if target_path.is_relative_to(upload_dir_resolved):
        target_path.unlink(missing_ok=True)
