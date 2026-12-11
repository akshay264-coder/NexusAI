# NexusAI — Phase 9 Security Validation Report

**Validation Scope:** White-box code audit plus automated HTTP and filesystem regression tests executed on `TestClient` against an isolated SQLite instance. This is an application-level security verification, **not** an external third-party penetration test.

---

## 1. Security Control Verification Matrix

| Security Area | Implementation Mechanism | Verified Behavior | Result |
|---|---|---|---|
| **Password Hashing** | Argon2id (`argon2-cffi` `PasswordHasher`) in `auth.py` | Passwords never persisted in plaintext; invalid credentials return `401` | **PASS** |
| **JWT Expiry** | `exp` + `iat` HS256 claims verified via `PyJWT` (`ACCESS_TOKEN_EXPIRE_MINUTES=30`) | Backdated/expired token returns HTTP `401 Token expired.` | **PASS** |
| **Refresh-Token Rotation** | `/api/v1/auth/refresh` revokes old refresh `jti` before issuing new token pair | Reusing a previously rotated refresh token returns HTTP `401` | **PASS** |
| **Token Revocation** | `/api/v1/auth/logout` stores access & refresh `jti` in `revoked_tokens` table | Subsequent `/api/v1/auth/me` with revoked access token returns HTTP `401` | **PASS** |
| **Mass-Assignment Guard** | First user (`User.count() == 0`) may register `ADMIN`; later `ADMIN` requests rejected | Post-bootstrap self-registration with `requested_role=ADMIN` returns HTTP `403` | **PASS** |
| **RBAC Enforcement** | Server-side `Depends(require_roles(...))` across all resource routers | `VIEWER` gets `403` on mutations; `ANALYST` gets `403` on `ADMIN`-only delete/graph rebuild/role update | **PASS** |
| **Unauthorized API Access** | Bearer `Authorization` header + `HttpOnly` cookie extraction | Unauthenticated calls to `/analytics/*`, `/graph/*`, `/investigations/*`, `/jobs/*` return `401` | **PASS** |
| **Upload Content Validation** | Allowlisted `.pdf/.csv/.json/.txt/.md`, `%PDF-` signature, UTF-8 JSON parse, null-byte check | `.exe` upload rejected (`400`); fake text-only `.pdf` rejected (`400`) | **PASS** |
| **Path Traversal Protection** | `DocumentIngestionPipeline.sanitize_filename()` + UUID storage names | `../../risk_memo.txt` stripped cleanly to basename; stored strictly under `UPLOAD_STORAGE_DIR` | **PASS** |
| **Request Size Limit** | `Content-Length` pre-check against `MAX_REQUEST_SIZE_BYTES` (26 MB) in middleware | Oversized request rejected with HTTP `413 Payload Too Large` | **PASS** |
| **Rate Limiting** | In-memory sliding window (`RateLimiterState`) per client IP | Burst exceeding configured RPM returns HTTP `429 Too Many Requests` | **PASS** |
| **CORS Restrictions** | Strict `ALLOWED_ORIGINS` list, explicit methods & headers | `http://localhost:3000` allowed; untrusted origin receives no `Access-Control-Allow-Origin` header | **PASS** |
| **SQL Injection Resistance** | Parameterized SQLAlchemy ORM queries + `text("SELECT 1")` only | Malicious SQL strings in login (`' OR '1'='1; DROP TABLE users; --`) return `401` with intact schema | **PASS** |
| **Security Headers & Logs** | `nosniff`, `DENY`, `strict-origin-when-cross-origin`, `/auth/*` `no-store`, `X-Request-ID` | Headers asserted on root & auth responses; structured access logs omit body secrets/tokens | **PASS** |
| **Secret Exposure Check** | `.gitignore` blocks `.env`; regex secret scan on source files | 0 hardcoded API keys (`sk-`, `sk-ant-`, `AKIA`) committed | **PASS** |

---

## 2. Production Hardening Checklist for Operators

1. **Override `SECRET_KEY`:** Replace the development fallback value before exposing over any network.
2. **Enable TLS Cookies:** Set `COOKIE_SECURE=true` behind an HTTPS reverse proxy (`Nginx` / ALB / Cloudflare).
3. **Restrict `ALLOWED_ORIGINS`:** Pin `ALLOWED_ORIGINS` strictly to the deployed frontend domain(s).
4. **Redis-Backed Rate Limiting:** When scaling Uvicorn beyond `--workers 1`, replace in-process sliding window state with Redis or API gateway throttling.
