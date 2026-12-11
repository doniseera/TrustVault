# TrustVault — Secure Document Sharing System

TrustVault is a full-stack secure document sharing web application built with **FastAPI**, **SQLAlchemy**, **SQLite**, and **React + Vite**. Owners can upload confidential documents into private server-side storage, grant per-user `view` or `download` permissions, revoke access immediately, and inspect a server-recorded audit trail of allowed and denied access attempts.

## Key security properties

- **Server-side authentication & authorization:** Passwords are hashed with `bcrypt`. Protected endpoints authenticate exclusively via signed JWT bearer tokens and verify ownership or active share permissions against the database on every request.
- **Private document storage:** Uploaded files are validated (path traversal checks, dangerous extension blocking, size limits) and stored under server-generated UUID filenames in `UPLOAD_DIR` outside the frontend directory. `UPLOAD_DIR` is never exposed as static content.
- **View-only vs. download separation:** Recipients with `view` permission can inspect metadata and load controlled previews (`/api/documents/{id}/preview`), while `/api/documents/{id}/download` enforces `owner` or `download` permission and rejects `view`-only requests with `403 Forbidden`.
- **Immediate revocation:** Revoking a share updates `is_revoked` in SQLite immediately; subsequent list, detail, preview, or download requests are denied on the very next request.
- **Audit trail:** Allowed and denied document/share actions are recorded with timestamp, actor, document, action, result, and reason.

## Project structure

- `backend/` — FastAPI application (`app/main.py`, `app/config.py`, `app/database.py`, `app/models.py`, `app/schemas.py`, `app/auth.py`, `app/dependencies.py`, `app/services/`, `app/routers/`) and `pytest` suite (`tests/`).
- `frontend/` — React + Vite + React Router interface (`src/api/client.js`, `src/context/AuthContext.jsx`, `src/components/Layout.jsx`, `src/pages/`).
- `.env.example` — Environment variable template (`SECRET_KEY`, `DATABASE_URL`, `UPLOAD_DIR`, `MAX_UPLOAD_SIZE_MB`, `FRONTEND_ORIGIN`).

## Environment setup

Copy `.env.example` to `.env` at the repository root (optional for local defaults, recommended for setting a strong `SECRET_KEY`):

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

## Run commands

### Backend (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

*(If `python` is not on your `PATH`, use your Python 3.11+ executable path such as `& "C:\Users\<user>\anaconda3\python.exe" -m venv .venv`.)*

### Backend (macOS / Linux)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Interactive API documentation is served at `http://127.0.0.1:8000/docs`.

### Frontend (Windows / macOS / Linux)

```bash
cd frontend
npm install
npm run dev
```

*(On Windows PowerShell with strict script execution policy, run `npm.cmd install` and `npm.cmd run dev`.)*

The Vite development server runs at `http://localhost:5173`. Set `VITE_API_BASE_URL` if your backend runs on a different URL than `http://127.0.0.1:8000`.

## Production Deployment (Render + Vercel)

- **Backend (Render):** Configured via [render.yaml](render.yaml) (`rootDir: backend`, `buildCommand: pip install -r requirements.txt`, `startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/api/health`).
  - Set `SECRET_KEY`, `DATABASE_URL` (PostgreSQL `postgresql://` or `postgres://` supported via `psycopg2-binary`), and `FRONTEND_ORIGIN=https://trust-vault-doniseera.vercel.app`.
- **Frontend (Vercel):** Set Root Directory to `frontend`.
  - [frontend/vercel.json](frontend/vercel.json) rewrites all client-side React Router routes to `/index.html`.
  - [frontend/.env.production](frontend/.env.production) sets `VITE_API_BASE_URL=https://trustvault-backend-wabr.onrender.com` (also configurable in Vercel Environment Variables).
  - Ensure **Vercel Deployment Protection** is disabled (or set to Standard Protection only for previews) if public users should reach `https://trust-vault-doniseera.vercel.app` without logging into Vercel SSO.

## Running tests

From `backend/` with the virtual environment activated:

```bash
pytest -v
```

Or on Windows without activating the environment:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

## Known limitations

- **Local SQLite & local disk storage:** Designed for local/single-node deployment; production deployments should use PostgreSQL, object storage or encrypted volumes, and HTTPS.
- **Inline previews:** Text files (`.txt`, `.md`, `.csv`, `.json`), PDFs, and common images (`.png`, `.jpg`, `.jpeg`, `.webp`) render inline via `/preview`; Office binaries (`.doc`, `.docx`, `.xls`, `.xlsx`, `.ppt`, `.pptx`) display metadata-only previews and require `download` permission to open the original file.
- **Client-side preview boundary:** Inline browser previews for PDFs/images still transmit renderable bytes to the browser session; `view`-only enforcement prevents calling `/download` or receiving attachment headers, but cannot prevent screenshots or OS-level capture on the recipient's device.
