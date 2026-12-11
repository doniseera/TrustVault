from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import User


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "test_trustvault.db"
    upload_dir = tmp_path / "private_storage"
    upload_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "1")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-pytest-only")
    get_settings.cache_clear()

    test_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_engine, "connect")
    def _enable_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine
    )
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client, TestingSessionLocal, upload_dir

    app.dependency_overrides.clear()
    test_engine.dispose()
    get_settings.cache_clear()


def _register_user(client: TestClient, full_name: str, email: str, password: str = "StrongPass123!"):
    res = client.post(
        "/api/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_registration_login_and_password_hashing(client):
    test_client, session_factory, _ = client

    reg = _register_user(test_client, "Alice Owner", "alice@example.com", "MySecretPass1!")
    assert reg["user"]["email"] == "alice@example.com"
    assert "access_token" in reg

    # Password must be stored as a bcrypt hash, never plaintext
    with session_factory() as db:
        user = db.query(User).filter(User.email == "alice@example.com").one()
        assert user.password_hash != "MySecretPass1!"
        assert user.password_hash.startswith("$2")

    # Duplicate email rejected
    dup = test_client.post(
        "/api/auth/register",
        json={"full_name": "Alice Two", "email": "alice@example.com", "password": "MySecretPass1!"},
    )
    assert dup.status_code == 409

    # Whitespace-padded short full_name rejected
    ws_name = test_client.post(
        "/api/auth/register",
        json={"full_name": " A ", "email": "short@example.com", "password": "MySecretPass1!"},
    )
    assert ws_name.status_code == 422

    # Wrong password rejected
    bad_login = test_client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds and /me returns user
    login = test_client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "MySecretPass1!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = test_client.get("/api/auth/me", headers=_auth_headers(token))
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"


def test_unauthenticated_requests_rejected(client):
    test_client, _, _ = client

    assert test_client.get("/api/auth/me").status_code == 401
    assert test_client.get("/api/documents").status_code == 401
    assert test_client.get("/api/documents/1").status_code == 401
    assert test_client.get("/api/documents/1/preview").status_code == 401
    assert test_client.get("/api/documents/1/download").status_code == 401
    assert test_client.get("/api/documents/1/shares").status_code == 401
    assert test_client.get("/api/documents/1/audit").status_code == 401
    assert test_client.get("/api/audit").status_code == 401


def test_upload_private_storage_filename_safety_and_size_limit(client):
    test_client, _, upload_dir = client
    owner = _register_user(test_client, "Alice Owner", "alice@example.com")
    headers = _auth_headers(owner["access_token"])

    # Valid upload stored under server-generated UUID name, not original filename
    upload = test_client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("quarterly-report.txt", b"Confidential Q4 revenue: $1.2M", "text/plain")},
        data={"title": "Q4 Revenue Report", "description": "Internal board memo"},
    )
    assert upload.status_code == 201, upload.text
    doc = upload.json()
    assert doc["original_filename"] == "quarterly-report.txt"
    assert doc["permission"] == "owner"
    assert "storage_filename" not in doc

    stored_files = list(upload_dir.iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].name != "quarterly-report.txt"
    assert stored_files[0].suffix == ".txt"

    # Private storage must never be served as static files
    static_probe = test_client.get(f"/storage/{stored_files[0].name}")
    assert static_probe.status_code == 404

    # Path traversal & dangerous filenames must be rejected
    for unsafe_name in [
        "../../etc/passwd.txt",
        "..\\secret.txt",
        "dir/nested.txt",
        "C:drive-relative.txt",
        "note.txt:ads",
        "malware.exe",
        "xss.html",
        "vector.svg",
    ]:
        bad = test_client.post(
            "/api/documents",
            headers=headers,
            files={"file": (unsafe_name, b"hello", "text/plain")},
        )
        assert bad.status_code == 400, f"Expected 400 for {unsafe_name}, got {bad.status_code}"

    # Empty file rejected
    empty = test_client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty.status_code == 400

    # Oversized upload (> 1 MB test limit) rejected with 413
    oversized = test_client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("big.txt", b"x" * (1024 * 1024 + 64), "text/plain")},
    )
    assert oversized.status_code == 413


def test_sharing_permissions_revocation_and_audit_trail(client):
    test_client, _, _ = client

    owner = _register_user(test_client, "Alice Owner", "alice@example.com")
    viewer = _register_user(test_client, "Bob Viewer", "bob@example.com")
    downloader = _register_user(test_client, "Carol Downloader", "carol@example.com")
    stranger = _register_user(test_client, "Eve Stranger", "eve@example.com")

    owner_h = _auth_headers(owner["access_token"])
    viewer_h = _auth_headers(viewer["access_token"])
    downloader_h = _auth_headers(downloader["access_token"])
    stranger_h = _auth_headers(stranger["access_token"])

    # Owner uploads confidential text and PDF documents
    txt_res = test_client.post(
        "/api/documents",
        headers=owner_h,
        files={"file": ("secret-plan.txt", b"Top secret launch plan.", "text/plain")},
        data={"title": "Secret Launch Plan"},
    )
    assert txt_res.status_code == 201
    doc_id = txt_res.json()["id"]

    # Non-owner without a share cannot view, preview, download, or manage shares even by guessing ID
    assert test_client.get(f"/api/documents/{doc_id}", headers=stranger_h).status_code == 403
    assert test_client.get(f"/api/documents/{doc_id}/preview", headers=stranger_h).status_code == 403
    assert test_client.get(f"/api/documents/{doc_id}/download", headers=stranger_h).status_code == 403
    assert test_client.get(f"/api/documents/{doc_id}/shares", headers=stranger_h).status_code == 403
    assert test_client.get(f"/api/documents/{doc_id}/audit", headers=stranger_h).status_code == 403
    assert test_client.get("/api/documents", headers=stranger_h).json()["shared_with_me"] == []

    # Non-owner cannot create shares
    stranger_share = test_client.post(
        f"/api/documents/{doc_id}/shares",
        headers=stranger_h,
        json={"recipient_email": "bob@example.com", "permission": "view"},
    )
    assert stranger_share.status_code == 403

    # Owner grants view-only share to Bob and download share to Carol
    s_view = test_client.post(
        f"/api/documents/{doc_id}/shares",
        headers=owner_h,
        json={"recipient_email": "bob@example.com", "permission": "view"},
    )
    assert s_view.status_code == 201, s_view.text
    view_share_id = s_view.json()["id"]

    s_dl = test_client.post(
        f"/api/documents/{doc_id}/shares",
        headers=owner_h,
        json={"recipient_id": downloader["user"]["id"], "permission": "download"},
    )
    assert s_dl.status_code == 201, s_dl.text
    dl_share_id = s_dl.json()["id"]

    # View-only recipient can view metadata & preview, but CANNOT download
    bob_detail = test_client.get(f"/api/documents/{doc_id}", headers=viewer_h)
    assert bob_detail.status_code == 200
    assert bob_detail.json()["permission"] == "view"
    assert bob_detail.json()["can_download"] is False
    assert bob_detail.json()["shares"] is None

    bob_preview = test_client.get(f"/api/documents/{doc_id}/preview", headers=viewer_h)
    assert bob_preview.status_code == 200
    assert bob_preview.json()["preview_type"] == "text"
    assert "Top secret launch plan." in bob_preview.json()["content"]

    bob_download = test_client.get(f"/api/documents/{doc_id}/download", headers=viewer_h)
    assert bob_download.status_code == 403

    # View-only recipient cannot update or revoke shares
    assert (
        test_client.patch(
            f"/api/documents/{doc_id}/shares/{view_share_id}",
            headers=viewer_h,
            json={"permission": "download"},
        ).status_code
        == 403
    )
    assert (
        test_client.delete(
            f"/api/documents/{doc_id}/shares/{dl_share_id}",
            headers=viewer_h,
        ).status_code
        == 403
    )

    # Download recipient can both preview and download original bytes
    carol_preview = test_client.get(f"/api/documents/{doc_id}/preview", headers=downloader_h)
    assert carol_preview.status_code == 200
    carol_download = test_client.get(f"/api/documents/{doc_id}/download", headers=downloader_h)
    assert carol_download.status_code == 200
    assert carol_download.content == b"Top secret launch plan."
    assert "attachment" in carol_download.headers.get("content-disposition", "").lower()

    # Owner upgrades Bob to download -> immediately allowed; downgrades back -> immediately blocked
    upgrade = test_client.patch(
        f"/api/documents/{doc_id}/shares/{view_share_id}",
        headers=owner_h,
        json={"permission": "download"},
    )
    assert upgrade.status_code == 200
    assert upgrade.json()["permission"] == "download"
    assert test_client.get(f"/api/documents/{doc_id}/download", headers=viewer_h).status_code == 200

    downgrade = test_client.patch(
        f"/api/documents/{doc_id}/shares/{view_share_id}",
        headers=owner_h,
        json={"permission": "view"},
    )
    assert downgrade.status_code == 200
    assert test_client.get(f"/api/documents/{doc_id}/download", headers=viewer_h).status_code == 403

    # Owner revokes Carol's share -> immediately denied on the very next request
    revoke = test_client.delete(
        f"/api/documents/{doc_id}/shares/{dl_share_id}",
        headers=owner_h,
    )
    assert revoke.status_code == 200
    assert revoke.json()["is_revoked"] is True

    assert test_client.get(f"/api/documents/{doc_id}", headers=downloader_h).status_code == 403
    assert test_client.get(f"/api/documents/{doc_id}/preview", headers=downloader_h).status_code == 403
    assert test_client.get(f"/api/documents/{doc_id}/download", headers=downloader_h).status_code == 403
    assert test_client.get("/api/documents", headers=downloader_h).json()["shared_with_me"] == []

    # Audit log captures both allowed and denied attempts for owner only
    assert test_client.get(f"/api/documents/{doc_id}/audit", headers=viewer_h).status_code == 403

    audit_res = test_client.get(f"/api/documents/{doc_id}/audit", headers=owner_h)
    assert audit_res.status_code == 200
    logs = audit_res.json()
    assert len(logs) > 0

    pairs = {(entry["actor_email"], entry["action"], entry["result"]) for entry in logs}
    assert ("alice@example.com", "document_upload", "allowed") in pairs
    assert ("alice@example.com", "share_create", "allowed") in pairs
    assert ("alice@example.com", "share_revoke", "allowed") in pairs
    assert ("bob@example.com", "document_preview", "allowed") in pairs
    assert ("bob@example.com", "document_download", "denied") in pairs
    assert ("carol@example.com", "document_download", "allowed") in pairs
    assert ("carol@example.com", "document_download", "denied") in pairs
    assert ("eve@example.com", "document_view", "denied") in pairs
    assert ("eve@example.com", "share_create", "denied") in pairs

    # Global owner audit endpoint respects filter & ownership
    denied_only = test_client.get("/api/audit?result=denied", headers=owner_h)
    assert denied_only.status_code == 200
    assert all(row["result"] == "denied" for row in denied_only.json())
    assert test_client.get("/api/audit", headers=stranger_h).json() == []

    # Re-sharing with Carol re-activates access immediately
    reshare = test_client.post(
        f"/api/documents/{doc_id}/shares",
        headers=owner_h,
        json={"recipient_email": "carol@example.com", "permission": "view"},
    )
    assert reshare.status_code == 201
    assert reshare.json()["is_revoked"] is False
    assert test_client.get(f"/api/documents/{doc_id}/preview", headers=downloader_h).status_code == 200
    assert test_client.get(f"/api/documents/{doc_id}/download", headers=downloader_h).status_code == 403


def test_inline_preview_metadata_preview_and_owner_delete(client):
    test_client, _, upload_dir = client
    owner = _register_user(test_client, "Alice Owner", "alice@example.com")
    viewer = _register_user(test_client, "Bob Viewer", "bob@example.com")
    owner_h = _auth_headers(owner["access_token"])
    viewer_h = _auth_headers(viewer["access_token"])

    # Upload PNG image and DOCX binary
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    png_res = test_client.post(
        "/api/documents",
        headers=owner_h,
        files={"file": ("diagram.png", png_bytes, "image/png")},
        data={"title": "Architecture Diagram"},
    )
    assert png_res.status_code == 201
    png_id = png_res.json()["id"]

    docx_res = test_client.post(
        "/api/documents",
        headers=owner_h,
        files={"file": ("contract.docx", b"PK\x03\x04dummy", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        data={"title": "Vendor Contract"},
    )
    assert docx_res.status_code == 201
    docx_id = docx_res.json()["id"]

    test_client.post(
        f"/api/documents/{png_id}/shares",
        headers=owner_h,
        json={"recipient_email": "bob@example.com", "permission": "view"},
    )
    test_client.post(
        f"/api/documents/{docx_id}/shares",
        headers=owner_h,
        json={"recipient_email": "bob@example.com", "permission": "view"},
    )

    # View-only inline image preview uses inline disposition & no-store, download blocked
    png_prev = test_client.get(f"/api/documents/{png_id}/preview", headers=viewer_h)
    assert png_prev.status_code == 200
    assert png_prev.headers.get("content-disposition") == "inline"
    assert "no-store" in png_prev.headers.get("cache-control", "")
    assert test_client.get(f"/api/documents/{png_id}/download", headers=viewer_h).status_code == 403

    # View-only DOCX preview returns metadata message without raw file bytes
    docx_prev = test_client.get(f"/api/documents/{docx_id}/preview", headers=viewer_h)
    assert docx_prev.status_code == 200
    assert docx_prev.json()["preview_type"] == "metadata"
    assert test_client.get(f"/api/documents/{docx_id}/download", headers=viewer_h).status_code == 403

    # Non-owner cannot delete; owner can delete and private file is removed while audit stays
    stranger = _register_user(test_client, "Eve Stranger", "eve@example.com")
    stranger_h = _auth_headers(stranger["access_token"])
    assert test_client.get(f"/api/documents/{png_id}", headers=stranger_h).status_code == 403

    assert test_client.delete(f"/api/documents/{png_id}", headers=viewer_h).status_code == 403
    assert len(list(upload_dir.iterdir())) == 2

    del_res = test_client.delete(f"/api/documents/{png_id}", headers=owner_h)
    assert del_res.status_code == 204
    assert len(list(upload_dir.iterdir())) == 1
    assert test_client.get(f"/api/documents/{png_id}", headers=owner_h).status_code == 404

    # Stranger must NEVER see deleted document's audit history in their own audit endpoint
    assert test_client.get("/api/audit", headers=stranger_h).json() == []

    audit_entries = test_client.get("/api/audit", headers=owner_h).json()
    assert any(
        e["action"] == "document_delete" and e["document_title"] == "Architecture Diagram"
        for e in audit_entries
    )
    assert any(
        e["actor_email"] == "eve@example.com" and e["result"] == "denied"
        for e in audit_entries
    )


def test_production_cors_and_database_url_normalization():
    from app.config import _normalize_database_url

    assert (
        _normalize_database_url("postgres://user:pass@host:5432/db")
        == "postgresql://user:pass@host:5432/db"
    )
    assert (
        _normalize_database_url("postgresql://user:pass@host:5432/db")
        == "postgresql://user:pass@host:5432/db"
    )


def test_vercel_cors_preflight_and_root_endpoint(client):
    test_client, _, _ = client
    root = test_client.get("/")
    assert root.status_code == 200
    assert root.json()["status"] == "ok"

    preflight = test_client.options(
        "/api/auth/login",
        headers={
            "Origin": "https://trust-vault-doniseera.vercel.app",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert preflight.status_code == 200
    assert (
        preflight.headers.get("access-control-allow-origin")
        == "https://trust-vault-doniseera.vercel.app"
    )
