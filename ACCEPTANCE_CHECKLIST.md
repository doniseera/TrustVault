# TrustVault acceptance checklist

- [x] User can register and log in.
- [x] Passwords are stored as hashes, never plaintext.
- [x] User can upload a document.
- [x] Uploaded files are stored privately, not served as public static files.
- [x] Owner can share a document with a registered user as `view` or `download`.
- [x] Unshared user cannot view or download the document, even by guessing its ID.
- [x] `view` recipient can preview but cannot download the original.
- [x] `download` recipient can preview and download.
- [x] Only the owner can create, update, and revoke shares.
- [x] Revoked recipient is denied on the very next protected request.
- [x] Audit log records successful and denied access attempts.
- [x] Unsafe filenames and path traversal attempts are rejected safely.
- [x] Backend tests cover the security rules.
- [ ] Frontend works with the real backend; no fake success states. *(Vite build, CORS, and OpenAPI contract verified; live Chrome UI click-through not run because `chrome_devtools` MCP is unavailable in this session.)*
- [x] README contains exact setup and run commands.
