# API and WebSocket reference

[Project overview](../README.md) · [FastAPI entry point](../backend/main.py) · [Routers](../backend/routers)

For authenticated HTTP routes, send `Authorization: Bearer <JWT>`. The default login token lifetime is 24 hours. Admins and members can both operate the door.

> **Private network only.** Keep the server behind restricted network access. In these tables, **Public** means the endpoint itself requires no login. Set both `SECRET_KEY` and `BACKEND_TOKEN` to independent random values before starting the server.

## Health

| Endpoint | Method | Access | Description |
| --- | --- | --- | --- |
| `/` / `/health` | `GET` | Public | API status and health check |

## Authentication

| Endpoint | Method | Access | Description |
| --- | --- | --- | --- |
| `/auth/login` | `POST` | Public | Authenticate with username and password and receive JWT |
| `/auth/logout` | `POST` | Signed in | Clear active session flag for current user |
| `/auth/me` | `GET` | Signed in | Get current authenticated user profile |
| `/auth/me/fcm-token` | `PATCH` | Signed in | Register or update Firebase Cloud Messaging token |
| `/auth/setup-pin` | `POST` | Signed in | Set fallback access PIN (minimum 4 characters) |
| `/auth/verify-pin` | `POST` | Public | Verify fallback access PIN and return 5-min JWT |
| `/auth/setup-totp` | `POST` | Signed in | Generate TOTP secret and return QR code PNG |
| `/auth/verify-otp` | `POST` | Public | Verify fallback TOTP code and return 5-min JWT |

## Door control

| Endpoint | Method | Access | Description |
| --- | --- | --- | --- |
| `/door/status` | `GET` | Signed in | Get current door lock status (`locked` / `unlocked`) |
| `/door/unlock` | `POST` | Admin or member | Remotely unlock door (`GPIO 18 HIGH`) with automatic relock after 7 seconds |
| `/door/lock` | `POST` | Admin or member | Immediately lock door (`GPIO 18 LOW`) |
| `/door/auto-unlock` | `POST` | Conditional | Face watcher requests a release. The server checks `X-Backend-Token` only when `BACKEND_TOKEN` is set |

## Authorized people and face enrollment

| Endpoint | Method | Access | Description |
| --- | --- | --- | --- |
| `/persons` | `GET` | Signed in | List registered authorized persons |
| `/persons/{person_id}` | `DELETE` | Admin | Remove a registered authorized person and reload encodings |
| `/persons/enroll/start` | `POST` | Admin | Pause face matching and capture preview frames with a 100 ms sleep between captures |
| `/persons/enroll/frame` | `GET` | Admin | Fetch latest live JPEG frame (app polls every 400 ms) |
| `/persons/enroll/scan` | `POST` | Admin | Detect face (`step="detect"`) or extract and save 128-D encoding (`step="register"`) |
| `/persons/enroll/stop` | `POST` | Admin | Stop enrollment stream and resume normal security monitoring |

## Alerts

| Endpoint | Method | Access | Description |
| --- | --- | --- | --- |
| `/alerts` | `GET` | Signed in | List doorbell, intruder, and access-request alerts |
| `/alerts/{alert_id}` | `GET` | Signed in | Fetch a single alert by ID |
| `/alerts/{alert_id}/approve` | `POST` | Admin or member | Approve visitor alert and unlock the door for 7s |
| `/alerts/{alert_id}/reject` | `POST` | Admin or member | Reject visitor alert |
| `/alerts/request-access` | `POST` | Signed in | Create an `access_request` alert with a snapshot. Neither current app role sees a request button |
| `/alerts/from-camera` | `POST` | Public | The face watcher uploads a photo of an unrecognized visitor |
| `/alerts` | `DELETE` | Admin or member | Clear all alerts and remove associated images |

| Alert type | Trigger | Cooldown |
| --- | --- | --- |
| `doorbell` | Physical button press | 15 seconds |
| `intruder` | Unrecognized face | 30 seconds across unknown faces |
| `access_request` | Authenticated API request | None in the handler |

When Firebase is configured, the notification includes `alert_id`, `type`, `alert_type` and `image_url`. The phone must be able to reach the image server to load the photo.

## User management

| Endpoint | Method | Access | Description |
| --- | --- | --- | --- |
| `/users` | `GET` / `POST` | Admin | List users or create a new Admin (max 2) / Member |
| `/users/{user_id}` | `PATCH` / `DELETE` | Admin | Update or remove another user (protects last remaining Admin) |
| `/users/{user_id}/reset-session` | `POST` | Admin | Clear a stuck `is_logged_in` flag so a user can sign back in |

## Media and logs

| Endpoint | Method | Access | Description |
| --- | --- | --- | --- |
| `/images/{filename}` | `GET` | Public | Serve a visitor or enrolled person's photo from `IMAGES_DIR` without login |
| `/static/{filename}` | `GET` | Public | Serve files from `IMAGES_DIR` via static mount without login |
| `/logs` | `GET` | Signed in | View historical door access and alert logs |

## WebSocket events

| Endpoint | Method | Access | Description |
| --- | --- | --- | --- |
| `/ws` | `WebSocket` | Public | The app supplies a `token` query parameter. The server skips validation and broadcasts `new_alert`, `door_status`, and `alert_updated` events |
