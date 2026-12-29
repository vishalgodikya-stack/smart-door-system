# 🔐 IoT Smart Door Security System

An end-to-end IoT Smart Door Security System powered by **Raspberry Pi 4**, **Real-Time Face Recognition (`Picamera2` + `dlib`)**, **FastAPI + WebSockets**, **Firebase Cloud Messaging (FCM)**, and a **Flutter Mobile App** for remote monitoring, live camera face enrollment, and role-based access control.

---

## ✨ Key Features

- **Real-Time Face Recognition & Auto-Unlock**: Continuously monitors the door via the Raspberry Pi Camera (`Picamera2`), extracts 128-dimensional facial encodings (`dlib` / `face_recognition`), and automatically unlocks the 12V solenoid lock for authorized individuals (with a 7-second auto-relock timer).
- **Live Camera Face Enrollment (`Enroll Face` Tab)**: Admins can register new authorized persons directly from the mobile app using a live stream from the Raspberry Pi camera—detecting face positioning (2× downscaled HOG detection on Pi 4 CPU), scanning facial features, and storing the 128-D face encoding in SQLite without uploading static gallery photos.
- **Differentiated Alerts & Push Notifications**: Sends real-time WebSocket events and FCM push notifications with captured visitor photos across three distinct alert types:
  - **Doorbell (`doorbell`)**: Hardware push-button press (15s cooldown) — *"Someone at the Door"*.
  - **Camera Intruder (`intruder`)**: Unrecognized face detected by camera (30s cooldown) — *"Unauthorized Person Detected"*.
  - **Access Request (`access_request`)**: In-app request — *"Access Request"*.
- **Username Auth & Role-Based Access Control (RBAC)**:
  - Username & password login with **single active device** enforcement (admins can reset a stuck session).
  - **Admin** (Max 2): Full door control, approve/reject/clear alerts, live face enrollment, manage authorized persons & users, and reset user sessions.
  - **Member**: Lock/unlock door, approve/reject/clear alerts, view authorized persons and access logs, and request access.
- **Local Push-Button & Buzzer Doorbell**: Hardware doorbell loop running on the Raspberry Pi (`GPIO 23` input button + `GPIO 24` active buzzer).

---

## 📁 Project Structure

```text
smart-door-system/
├── README.md
├── simulate_camera.py              # CLI helper to send a local image to /alerts/from-camera
├── backend/                        # FastAPI server & Raspberry Pi hardware modules
│   ├── .env.example                # Environment variable template
│   ├── face_recognition_module/
│   │   ├── door_controller.py      # Standalone GPIO 18 lock controller utility
│   │   └── face_watcher.py         # Picamera2 loop, face matching & live enrollment stream
│   ├── routers/
│   │   ├── auth_router.py          # JWT auth, logout, FCM token, PIN & TOTP endpoints
│   │   ├── door_router.py          # GPIO 18 TIP122 lock control & 7s auto-lock timer
│   │   ├── alerts_router.py        # Doorbell/intruder/access alerts & FCM notifications
│   │   ├── persons_router.py       # Authorized persons CRUD & live camera enrollment API
│   │   ├── media_router.py         # Image serving (/images) & access history (/logs)
│   │   └── users_router.py         # User management & session reset (Admin only)
│   ├── auth.py                     # Password hashing, JWT verification & role guards
│   ├── database.py                 # SQLAlchemy ORM models (SQLite)
│   ├── doorbell.py                 # Background GPIO 23/24 push-button & buzzer listener
│   ├── main.py                     # FastAPI entrypoint, WebSocket hub & lifespan hooks
│   ├── models.py                   # Pydantic request/response schemas
│   ├── simulate_camera.py          # Dummy alert smoke-test script
│   ├── test_auth_system.py         # Backend auth & RBAC verification tests
│   ├── websocket_manager.py        # Real-time WebSocket connection & broadcast manager
│   └── requirements.txt            # Python dependencies
└── smart_door_app/                 # Flutter mobile app (Android; web assets included)
    ├── README.md                   # Mobile app quickstart
    ├── test/                       # Unit & widget tests
    └── lib/
        ├── config/api_config.dart  # Backend HTTPS & WebSocket endpoint definitions
        ├── models/                 # Dart data models (User, Alert, Log, Person)
        ├── providers/              # Riverpod state management (Auth, Door, Alerts)
        ├── screens/                # Dashboard, Enroll Face, Alerts, History, Persons, Users, Settings
        ├── services/               # REST API, Auth, WebSocket & FCM Notification services
        └── widgets/                # Reusable UI cards and role badges
```

---

## 🔌 Hardware Architecture & GPIO Wiring (Raspberry Pi 4)

### 1. Solenoid Door Lock Driver (`TIP122` NPN Darlington Transistor)
Because the Raspberry Pi 4 outputs `3.3V` logic (max ~16 mA per pin) while the solenoid lock requires `12V DC` (~500 mA–1 A), a **TIP122 NPN Darlington transistor** is used as a low-side switch with a **1N4007 flyback diode** across the solenoid terminals to suppress inductive kickback:

| Component / Signal | Raspberry Pi 4 Pin | Connection Details |
|---|---|---|
| **Door Control Signal** | `GPIO 18` (Physical Pin 12) | Connected to **TIP122 Base (Pin 1)** via a `1 kΩ` resistor |
| **Solenoid Negative (-)** | — | Connected to **TIP122 Collector (Pin 2)** + **1N4007 Anode** |
| **Solenoid Positive (+)** | — | Connected to **12V DC Adapter (+)** + **1N4007 Cathode (Silver Band)** |
| **Common Ground** | `GND` (Physical Pin 9) | Connected to **TIP122 Emitter (Pin 3)** and **12V DC Adapter (-)** |

### 2. Doorbell Push-Button & Buzzer
| Component | Raspberry Pi 4 Pin | Connection Details |
|---|---|---|
| **Push Button** | `GPIO 23` (Physical Pin 16) & `GND` (Pin 14) | Internal pull-up enabled (`active-LOW` when pressed) |
| **Active Buzzer** | `GPIO 24` (Physical Pin 18) & `GND` (Pin 20) | Driven `HIGH` while button is pressed |

---

## 🌐 API & WebSocket Endpoints

| Endpoint | Method | Access Role | Description |
|---|---|---|---|
| `/` / `/health` | `GET` | Public | API status and health check |
| `/auth/login` | `POST` | Public | Authenticate with username & password and receive JWT |
| `/auth/logout` | `POST` | Any Authenticated | Clear active session flag for current user |
| `/auth/me` | `GET` | Any Authenticated | Get current authenticated user profile |
| `/auth/me/fcm-token` | `PATCH` | Any Authenticated | Register or update Firebase Cloud Messaging token |
| `/auth/setup-pin` | `POST` | Any Authenticated | Set fallback access PIN (backend requires 4+ digits) |
| `/auth/verify-pin` | `POST` | Public | Verify fallback access PIN and return 5-min JWT |
| `/auth/setup-totp` | `POST` | Any Authenticated | Generate TOTP secret and return QR code PNG |
| `/auth/verify-otp` | `POST` | Public | Verify fallback TOTP code and return 5-min JWT |
| `/door/status` | `GET` | Any Authenticated | Get current door lock status (`locked` / `unlocked`) |
| `/door/unlock` | `POST` | Admin, Member | Remotely unlock door (`GPIO 18 HIGH`) with 7s auto-relock |
| `/door/lock` | `POST` | Admin, Member | Immediately lock door (`GPIO 18 LOW`) |
| `/door/auto-unlock` | `POST` | Face Watcher (`X-Backend-Token`) | Triggered by `face_watcher.py` upon recognizing an authorized face |
| `/persons` | `GET` | Any Authenticated | List registered authorized persons |
| `/persons/{person_id}` | `DELETE` | Admin | Remove a registered authorized person and reload encodings |
| `/persons/enroll/start` | `POST` | Admin | Signal `face_watcher.py` to capture at `~10 FPS` and pause alerts |
| `/persons/enroll/frame` | `GET` | Admin | Fetch latest live JPEG frame (app polls at `~2.5 FPS`) |
| `/persons/enroll/scan` | `POST` | Admin | Detect face (`step="detect"`) or extract & save 128-D encoding (`step="register"`) |
| `/persons/enroll/stop` | `POST` | Admin | Stop enrollment stream and resume normal security monitoring |
| `/alerts` | `GET` | Any Authenticated | List doorbell, intruder, and access-request alerts |
| `/alerts/{alert_id}` | `GET` | Any Authenticated | Fetch a single alert by ID |
| `/alerts/{alert_id}/approve` | `POST` | Admin, Member | Approve visitor alert and unlock the door for 7s |
| `/alerts/{alert_id}/reject` | `POST` | Admin, Member | Reject visitor alert |
| `/alerts/request-access` | `POST` | Any Authenticated | Capture live snapshot and notify Admins/Members |
| `/alerts/from-camera` | `POST` | Internal (`face_watcher.py`) | Upload unauthorized visitor image (no token check currently enforced) |
| `/alerts` | `DELETE` | Admin, Member | Clear all alerts and remove associated images |
| `/users` | `GET` / `POST` | Admin | List users or create a new Admin (max 2) / Member |
| `/users/{user_id}` | `PATCH` / `DELETE` | Admin | Update or remove another user (protects last remaining Admin) |
| `/users/{user_id}/reset-session` | `POST` | Admin | Clear a stuck `is_logged_in` flag so a user can sign back in |
| `/images/{filename}` | `GET` | Public | Serve visitor or authorized person image from `IMAGES_DIR` |
| `/logs` | `GET` | Any Authenticated | View historical door access and alert logs |
| `/ws` | `WebSocket` | Unauthenticated* | Real-time broadcast stream (`new_alert`, `door_status`, `alert_updated`) |

*\*`/ws` accepts a `?token=` query param from the app but does not currently enforce token validation server-side.*

---

## 🖥️ Backend Setup (Raspberry Pi 4)

### 1. Install Dependencies
```bash
cd backend
cp .env.example .env
nano .env  # Configure SECRET_KEY, BACKEND_TOKEN, BASE_URL, and initial ADMIN1_*/ADMIN2_* credentials

pip install -r requirements.txt
pip install RPi.GPIO picamera2 face_recognition numpy requests
```
*(To enable FCM push notifications, place your `firebase-service-account.json` in `backend/firebase-service-account.json`.)*

### 2. Run the FastAPI Server & Face Watcher
```bash
# Development server (auto-reload enabled)
python3 main.py

# Production / systemd (without reload)
uvicorn main:app --host 0.0.0.0 --port 8000

# In a separate terminal (or via systemd service), start the camera watcher
python3 face_recognition_module/face_watcher.py
```

### 3. Remote Access (Tailscale)
Keep **Tailscale** running on both the Raspberry Pi and the mobile device for direct, low-latency access—this is required for reliable live camera streaming during face enrollment:
```bash
# Optional: expose HTTPS / wss:// via Tailscale Funnel for API & alerts
sudo tailscale funnel --bg 8000
```

### 4. Backend Auth Tests
```bash
cd backend
python3 test_auth_system.py
```
*(Runs against an isolated temporary SQLite database and does not modify `smart_door.db`.)*

---

## 📱 Flutter Mobile App Setup

### 1. Configure Backend URL & Build APK
Pass your Raspberry Pi Tailscale URL via `--dart-define` (or update the placeholder in `smart_door_app/lib/config/api_config.dart` locally without committing it):
```bash
cd smart_door_app
flutter pub get
flutter build apk --release --no-tree-shake-icons --dart-define=API_BASE_URL=https://your-pi-hostname.ts.net
```
*(Place your `google-services.json` in `smart_door_app/android/app/google-services.json` before building for Firebase Cloud Messaging.)*

---

## 🏗️ Tech Stack

| Layer | Technology |
|---|---|
| **Mobile App** | Flutter (Dart), Riverpod, GoRouter |
| **Backend API** | FastAPI (Python), SQLAlchemy, Uvicorn |
| **Database** | SQLite (`smart_door.db`) |
| **Real-Time Events** | WebSockets + Firebase Cloud Messaging (FCM) |
| **Computer Vision** | `Picamera2`, `dlib`, `face_recognition`, NumPy, Pillow |
| **Hardware Control** | `RPi.GPIO` (TIP122 Solenoid Driver + Push-Button/Buzzer Doorbell) |
| **Authentication** | JWT + `bcrypt` (Username & Password, Max 2 Admins, Single Active Device) |
