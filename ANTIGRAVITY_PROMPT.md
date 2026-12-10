# Antigravity implementation prompt

Build a complete, polished, working web application named **TrustVault — Secure Document Sharing System** in this repository.

## Product goal
Users can securely upload confidential documents and share them with specifically selected registered users. The owner chooses whether each recipient can **view only** or **download**. The owner can revoke access, and revocation must take effect immediately on the next server request. The system must maintain an auditable record of who attempted to access a document and when.

## Required stack
- Backend: Python 3.11+, FastAPI, SQLAlchemy, SQLite for local development, Pydantic.
- Authentication: JWT access tokens, secure password hashing (bcrypt or Argon2).
- Frontend: React + Vite, React Router, a clean responsive UI.
- Tests: pytest.
- Use environment variables for secrets and configuration. Provide `.env.example`.

## Required features
1. Registration and login with validation and hashed passwords.
2. Authenticated dashboard showing documents owned by the logged-in user and documents shared with them.
3. Upload documents with safe filename handling, size limits, and private server-side storage.
4. List, view, and download documents according to permissions.
5. Share a document with a registered recipient by email or user ID, selecting `view` or `download`.
6. Update a share permission.
7. Revoke a share. Revocation must be checked from the database on every protected request; do not rely on cached or long-lived signed download links.
8. Audit log with timestamp, actor, document, action, result, and reason where appropriate.
9. Owner-only management of shares and audit history.
10. Helpful loading, empty, success, and error states in the UI.

## Mandatory authorization rules
- A user may access a document if they are its owner, or if they have an active share for that document.
- A recipient with `view` permission may preview/read through a controlled server endpoint but must not download the original file.
- A recipient with `download` permission may view and download.
- Only the owner may create, change, or revoke shares.
- A user must never access another user's document by changing an ID in the URL.
- Validate all IDs and permissions on the backend. Frontend hiding buttons is not authorization.
- Check current share status and permission on every view/download request so revocation is immediate.
- Record successful and denied access attempts in an audit log without leaking sensitive file contents.
- Prevent path traversal and unsafe filenames. Generate server-side storage names; never use user filenames as filesystem paths.
- Do not expose private upload storage through static hosting.
- Add sensible upload size/type validation and return safe error messages.

## UI direction
Create a professional security-product interface: deep navy/indigo base, restrained teal accent, clear typography, responsive layout, accessible contrast. Include:
- Login and registration screens.
- Dashboard with summary cards and document table/list.
- Upload flow.
- Document detail/share management screen.
- Shared-with-me view.
- Audit log view.
Use realistic sample empty states, but do not hardcode fake security events as real records.

## API expectations
Design REST endpoints for auth, documents, shares, and audit logs. Use dependency-based authentication and centralized authorization helpers. Return appropriate HTTP status codes (401 unauthenticated, 403 forbidden, 404 not found where appropriate, 413 too large, 422 validation).

## Engineering requirements
- Organize code into clear modules (models, schemas, auth, dependencies, routers/services).
- Include database initialization/migrations appropriate for local development.
- Include tests for:
  1. Unauthenticated access is rejected.
  2. A non-owner without a share cannot access a document.
  3. View permission allows preview but blocks download.
  4. Download permission allows both preview and download.
  5. Revoking access blocks the recipient immediately on the next request.
  6. Only the owner can manage shares.
  7. Access attempts are recorded in the audit log.
- Add clear README instructions for Windows and macOS/Linux.
- Add `.env.example`; never commit real secrets.
- Handle CORS for the local Vite development server.
- Do not leave placeholder buttons, TODO-only implementations, or fake success messages.
- Do not invent test results. Run tests and report exactly what passed or failed.
- If a feature cannot be completed, state that clearly instead of pretending it works.

## Execution plan
1. Inspect the existing repository before changing files.
2. Build backend models, auth, authorization, storage, API, and tests.
3. Build frontend pages and connect them to real API endpoints.
4. Install dependencies and run backend tests.
5. Run both apps and fix runtime/build errors.
6. Verify all acceptance criteria in `ACCEPTANCE_CHECKLIST.md`.
7. Update README with exact commands and any known limitations.

Start by inspecting the repository and then implement the complete application. Do not just explain what you would do; make the changes in the project files.
