# Security Architecture & Hardening (`docs/security.md`)

NexusAI implements defense-in-depth across authentication, authorization, HTTP headers, upload verification, persistence, and secret management.

---

## 1. Authentication Lifecycle

- **Password Hashing:** `argon2-cffi` (`PasswordHasher`) hashes passwords using Argon2id prior to storage in the `users` table (`hashed_password`).
- **Bootstrap & Mass-Assignment Prevention:** `GET /api/v1/auth/bootstrap-status` reports whether `User.count() == 0`. Only the very first registered user may initialize `ADMIN`; subsequent self-registrations attempting `requested_role="ADMIN"` receive HTTP `403`.
- **Short-Lived JWTs & Refresh Rotation:** Access tokens expire in 30 minutes (`ACCESS_TOKEN_EXPIRE_MINUTES=30`); refresh tokens expire in 7 days (`REFRESH_TOKEN_EXPIRE_DAYS=7`). Refreshing rotates to a new pair and inserts the old refresh `jti` into `revoked_tokens`.
- **Session Revocation:** `/api/v1/auth/logout` revokes active access and refresh `jti` identifiers in `revoked_tokens` and clears `HttpOnly` auth cookies.

---

## 2. Role-Based Access Control (RBAC)

Server-side dependencies (`require_roles(ADMIN, ANALYST, VIEWER)`) enforce authorization independently of UI visibility:
- **`VIEWER`:** Read-only analytics, datasets, investigations, graph inspection, and experiment history.
- **`ANALYST`:** All `VIEWER` capabilities plus creating/running investigations, executing/comparing scenarios, uploading/searching documents, running benchmark evaluations, and managing background jobs.
- **`ADMIN`:** Full access, including `DELETE /api/v1/documents/{id}`, `POST /api/v1/graph/build`, and `PATCH /api/v1/auth/users/{user_id}/role`.

---

## 3. Input, Upload & API Protections

- **Upload Security:** Filename sanitization strips `..`, `/` and `\\`; validates extensions (`.pdf`, `.csv`, `.json`, `.txt`, `.md`); checks magic header (`%PDF-` for PDFs), UTF-8 JSON parse validity, and zero null bytes for text/CSV; persists under UUID filenames inside `UPLOAD_STORAGE_DIR` (25 MB limit).
- **Middleware Controls (`backend/app/security/middleware.py`):** Sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Cache-Control: no-store` on `/auth/*`, `Content-Length` 26 MB guard (`413`), and sliding-window rate limiting (`429`).
- **SQL Injection & Secret Hygiene:** Parameterized SQLAlchemy ORM queries throughout; `.env` git-ignored; credentials never logged in structured JSON request telemetry.
