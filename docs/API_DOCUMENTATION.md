# API Documentation

Base URL (local): `http://localhost:8000`
Interactive OpenAPI / Swagger UI: `http://localhost:8000/docs`

## Authentication & Security
- Supported auth modes:
  - **Browser:** `HttpOnly`, `SameSite=Lax` cookies (`access_token`, `refresh_token`) plus double-submit CSRF header `X-CSRF-Token` matching `csrf_token` cookie on `POST`/`PUT`/`PATCH`/`DELETE`.
  - **API clients:** `Authorization: Bearer <JWT>`.
- Token signing: `HS256` with `JWT_SECRET_KEY` (>= 32 chars from `.env`), claims `sub`, `role`, `iat`, `exp`, `iss`, `aud`, `jti`, `token_version`.
- Password hashing: Argon2 (`argon2-cffi`).
- Rate limiting: `POST /api/auth/{login,register}` and `POST /api/v1/auth/{login,register}` enforce sliding-window rate limits (`RATE_LIMIT_AUTH_PER_MINUTE`, returns `429` + `Retry-After: 60`).
- Security headers on all responses: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`.

---

## Health & Root
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/` | Public | Service metadata and docs/health URLs |
| `GET` | `/api/v1/health` | Public | Liveness and database connectivity check |

## Authentication (`/api/auth` & `/api/v1/auth`)
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/register` | Public (rate-limited) | Register `CITIZEN` account (blocks self-assigned `ADMIN`/`OFFICER`) |
| `POST` | `/login` | Public (rate-limited) | Authenticate, set HttpOnly JWT + CSRF cookies |
| `POST` | `/refresh` | Refresh cookie + CSRF | Rotate refresh token with reuse detection |
| `POST` | `/logout` | Authenticated + CSRF | Increment `token_version`, revoke tokens, clear cookies |
| `GET` | `/me` | Authenticated | Return authenticated user's safe profile |

## Operations (Locations, Disasters, SOS)
| Method | Path | Roles | Description |
| --- | --- | --- | --- |
| `GET`/`POST` | `/api/v1/locations` | Authenticated / Officer+ | Manage WGS84-validated locations |
| `GET`/`POST` | `/api/v1/disasters` | Authenticated | List (role-scoped) or report disaster events |
| `GET` | `/api/v1/disasters/{event_id}` | Role/owner-scoped | Disaster event detail + status audit history |
| `POST` | `/api/v1/disasters/{event_id}/verify` | `OFFICER`, `ADMIN` | Verify or mark false alarm |
| `PATCH` | `/api/v1/disasters/{event_id}/status` | `OFFICER`, `ADMIN` | Update disaster status |
| `GET`/`POST` | `/api/v1/sos` | Role/owner-scoped | List or submit SOS (runs Phase 8 priority + alerts officers) |
| `GET` | `/api/v1/sos/{sos_id}` | Owner / Assigned / Officer+ | Detailed SOS request + history |
| `PATCH` | `/api/v1/sos/{sos_id}/status` | Assigned / `OFFICER`, `ADMIN` | Update SOS lifecycle status |

## AI Emergency Prioritization (`/api/priority` & `/api/v1/priority`)
| Method | Path | Roles | Description |
| --- | --- | --- | --- |
| `POST` | `/predict` | Authenticated | Compute explainable priority score, category, reasons, and fallback info |
| `GET` | `/requests` | `OFFICER`, `ADMIN` | Sorted SOS queue (`CRITICAL -> HIGH -> MEDIUM -> LOW`) |
| `GET` | `/benchmark` | `OFFICER`, `ADMIN` | Deterministic FIFO vs AI-assisted prioritization benchmark |
| `GET` | `/{sos_id}` | Owner / Assigned / `OFFICER`, `ADMIN` | Detailed priority breakdown for one SOS |
| `PATCH` | `/{sos_id}/override` | `OFFICER`, `ADMIN` | Manual priority override (mandatory reason >= 5 chars) |

## GIS Map (`/api/v1/map`)
| Method | Path | Roles | Description |
| --- | --- | --- | --- |
| `GET` | `/data` | Authenticated | Role-scoped, privacy-safe disaster/SOS/team markers; filters `priority`, `category`, `status`, `q`; returns `invalid_or_missing_coords_count` and priority legend |

## Rescue Teams (`/api/v1/rescue-teams`)
| Method | Path | Roles | Description |
| --- | --- | --- | --- |
| `GET` | `` | `ADMIN`, `OFFICER`, `RESCUE_MEMBER` | List teams (`status`, `specialization`, `mine_only`) |
| `POST` | `` | `ADMIN`, `OFFICER` | Register team (skills, equipment, phone, live GPS) |
| `GET` | `/leaders` | `ADMIN`, `OFFICER` | List active `RESCUE_MEMBER` users eligible as leaders |
| `GET` | `/{team_id}` | `ADMIN`, `OFFICER`, `RESCUE_MEMBER` | Team details |
| `PATCH` | `/{team_id}` | `ADMIN`, `OFFICER` | Update profile, skills, equipment, or activate/deactivate |
| `PATCH` | `/{team_id}/location` | `ADMIN`, `OFFICER`, or team leader | Update validated WGS84 GPS coordinates |
| `PATCH` | `/{team_id}/availability` | `ADMIN`, `OFFICER`, or team leader | Update operational status with audit log |
| `GET` | `/{team_id}/history` | `ADMIN`, `OFFICER`, or team leader | Assignment & status audit history |

## Rescue Assignments & Recommendations (`/api/v1/assignments`)
| Method | Path | Roles | Description |
| --- | --- | --- | --- |
| `GET` | `` | `ADMIN`, `OFFICER`, `RESCUE_MEMBER` | List assignments (`status`, `team_id`, `sos_request_id`) |
| `POST` | `` | `ADMIN`, `OFFICER` | Officer-approved dispatch (blocks duplicates `409`, unavailable/`DEPLOYED` `400`) |
| `GET` | `/recommendations/{sos_id}` | `ADMIN`, `OFFICER` | Advisory ranked teams (Haversine distance, skills, equipment, capacity); never auto-assigns |
| `GET` | `/{assignment_id}` | Assigned / `ADMIN`, `OFFICER` | Mission details + status audit trail |
| `GET` | `/{assignment_id}/history` | Assigned / `ADMIN`, `OFFICER` | Ordered mission audit history |
| `POST` | `/{assignment_id}/accept` | Assigned / `ADMIN`, `OFFICER` | Confirm mission acceptance |
| `PATCH` | `/{assignment_id}/progress` | Assigned / `ADMIN`, `OFFICER` | Advance status (`EN_ROUTE`, `ON_SITE`, `IN_PROGRESS`) |
| `POST` | `/{assignment_id}/complete` | Assigned / `ADMIN`, `OFFICER` | Complete or abort mission with rescued count and notes |
| `POST` | `/{assignment_id}/cancel` | Assigned / `ADMIN`, `OFFICER` | Cancel mission with mandatory reason (>= 5 chars) |

## Real-Time Notifications (`/api/v1/notifications`)
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `` | Authenticated | List current user's notifications (`unread_only`) |
| `GET` | `/unread-count` | Authenticated | Return unread notification count |
| `PATCH` | `/{notification_id}/read` | Owner | Mark notification read |
| `POST` | `/read-all` | Authenticated | Mark all current user's notifications read |
| `WS` | `/ws` | Cookie or `?token=` JWT | Authenticated real-time notification stream (rejects invalid tokens with close `1008`; supports `ping`/`pong`) |

## Offline Communication Simulation (`/api/v1/offline-sim`)
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/messages` | Authenticated | List synced messages (own for citizen/rescue; all for officer/admin) |
| `POST` | `/sync` | Authenticated | Idempotent software-level message sync keyed by `client_message_id` |

## Analytics (`/api/v1/analytics`)
| Method | Path | Roles | Description |
| --- | --- | --- | --- |
| `GET` | `/summary` | `ADMIN`, `OFFICER` | Real-DB KPIs + 6 chart series (`start_date`, `end_date`, `category`, `priority`, `status`) |
| `GET` | `/export.csv` | `ADMIN`, `OFFICER` | Sanitized CSV export (no citizen email/phone) |
