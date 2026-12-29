# IoT Smart Door Security System

A Raspberry Pi 4 recognizes enrolled residents at the door. When a visitor rings the bell or the camera sees an unfamiliar face, a resident can review the alert on Android and approve or reject entry. An admin can also start face enrollment remotely while the person stands at the door camera.

[Android app](#android-app) · [Circuit diagram](docs/hardware.md) · [Run the prototype](#run-the-prototype) · [Tests](docs/testing.md) · [API reference](docs/api.md)

![The camera and doorbell feed the Pi. The Pi controls a solenoid through a TIP122 and exchanges alerts and decisions with the Flutter app.](docs/assets/architecture.svg)

## What happens at the door

| Event | Response |
| --- | --- |
| Enrolled face | The Pi records the matched name, energizes the 12 V solenoid and schedules a relock after **7 seconds**. |
| Unknown face | The lock stays in its current state. A photo alert goes to the app. Further unknown-face alerts pause for **30 seconds**. |
| Doorbell press | The buzzer sounds while the button is held. A separate **15-second** cooldown limits alerts. The photo comes from the latest frame, with a placeholder if it is missing or empty. |
| Resident decision | Approval unlocks the door for the same seven-second interval. Rejection leaves the lock unchanged. The system logs either decision. |

## Android app

<p align="center">
  <a href="docs/assets/dashboard.png"><img src="docs/assets/dashboard.png" width="32%" alt="Dashboard with a locked door and a pending approval"></a>
  <a href="docs/assets/alerts.png"><img src="docs/assets/alerts.png" width="32%" alt="Doorbell and camera alerts with approval and rejection controls"></a>
  <a href="docs/assets/enrollment.png"><img src="docs/assets/enrollment.png" width="32%" alt="Admin enrollment screen with the camera idle"></a>
</p>

*Door controls, visitor alerts and face enrollment. Select a preview to enlarge it. These Flutter screens use sample data and contain no visitor photos.*

**Members and admins** can control the lock, decide on alerts and view enrolled people and activity logs. **Admins** can enroll faces and manage accounts. The system supports up to two admins.

## How the Pi recognizes a resident

1. **Detect.** The [camera process](backend/face_recognition_module/face_watcher.py) captures 640 × 480 frames. A histogram of oriented gradients (HOG) detector locates faces. With no face in view, the process waits for the next frame.
2. **Align and encode.** Five facial landmarks guide alignment. A pretrained dlib network converts each face into a 128-number embedding. [Enrollment](backend/routers/persons_router.py) saves the embedding in SQLite and a photo on the Pi without retraining the model.
3. **Match.** The watcher chooses the smallest Euclidean distance to a stored embedding. With the [default comparison rule](https://face-recognition.readthedocs.io/en/latest/_modules/face_recognition/api.html#compare_faces), a distance of **0.60 or less** qualifies. Accuracy must be measured separately with enrolled and unfamiliar people.

### Why enrollment uses two resolutions

Full-resolution face detection slowed enrollment on the Pi 4. The backend now searches a **320 × 240** image, which has one quarter of the original pixels. It doubles the coordinates of the detected box and extracts the embedding from the **640 × 480** original. A [regression test](backend/test_door_flows.py) checks both sizes and the coordinate conversion.

The watcher owns the camera and atomically replaces `/dev/shm/latest_frame.jpg` in RAM. FastAPI reads the latest frame for the [Flutter preview](smart_door_app/lib/screens/enroll_face_tab.dart), which polls every 400 ms. Normal face matching pauses during enrollment and resumes with the updated list.

### Hardware and communication

- **Lock circuit.** GPIO 18 switches a TIP122 driver. A separate 12 V supply powers the solenoid, with a 1N4007 flyback diode across the coil. The [wiring guide](docs/hardware.md) also shows the button and buzzer.
- **Phone connection.** The Flutter client sends commands to FastAPI over Tailscale. WebSockets update the dashboard. Firebase Cloud Messaging delivers push notifications when configured.
- **Accounts.** The [backend](backend/auth.py) stores bcrypt password hashes and signs login tokens with HS256. The default token lifetime is 24 hours.

## Verification and limits

The [test guide](docs/testing.md) covers **14 Python tests**, **12 Flutter tests** and a separate authentication script. The tests simulate the camera, GPIO, time and network requests. The guide includes a bench procedure for measuring false accepts, false rejects and alert delivery time.

The app displays the last lock command. There is no sensor to verify bolt position, and face recognition has no liveness check.

> [!WARNING]
> **Private-network prototype.** Keep the API off the public internet. Some media, camera and WebSocket routes lack authentication. Configure independent signing and camera secrets before startup. See the [access rules](docs/api.md).

## Run the prototype

<details>
<summary><strong>1. Prepare Raspberry Pi OS (64-bit)</strong></summary>

Start in the repository root on a Pi 4 with a working CSI camera. Use a virtual environment that can access the Raspberry Pi OS camera and GPIO packages. The commands below assume those system packages and the build dependencies for dlib are installed.

```bash
cd backend
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install -r requirements.txt "bcrypt==4.0.1"
python -m pip install face_recognition numpy
umask 077
python - <<'PY'
from pathlib import Path
from secrets import token_hex

template = Path(".env.example").read_text(encoding="utf-8")
with open(".env", "x", encoding="utf-8") as config:
    for line in template.splitlines():
        key = line.partition("=")[0]
        if key in ("SECRET_KEY", "BACKEND_TOKEN"):
            line = f"{key}={token_hex(32)}"
        print(line, file=config)
PY
```

The setup script creates `.env` with two independent random secrets. It stops if the file already exists. For an existing installation, check `SECRET_KEY` and `BACKEND_TOKEN` against [the template](backend/.env.example) and replace any example values. For a new database, set `ADMIN1_USERNAME` and `ADMIN1_PASSWORD`. Leave both second-admin fields blank unless needed. Changing seed values does not update existing passwords.

Keep `API_URL=http://127.0.0.1:8000` for the watcher. Set `BASE_URL` to the private HTTPS origin that the phone can reach. Keep the default SQLite file `backend/smart_door.db` because the watcher looks for it directly. For push notifications, place the private Firebase service account file at `backend/firebase-service-account.json`.

</details>

<details>
<summary><strong>2. Start the API and camera watcher</strong></summary>

In the activated backend environment, start the server bound to loopback.

```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Use a second terminal in `backend/`. The watcher reads its settings at import time, so load them before the process starts.

```bash
source .venv/bin/activate
python -m dotenv -f .env run -- python face_recognition_module/face_watcher.py
```

Check `http://127.0.0.1:8000/health` on the Pi. Configure [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) to forward private HTTPS traffic to that local server. Keep the Pi and phone on the same restricted tailnet.

</details>

<details>
<summary><strong>3. Build the Flutter Android app</strong></summary>

Place the matching Firebase Android configuration at `smart_door_app/android/app/google-services.json`. From the repository root, replace the example origin with the same private HTTPS origin used for `BASE_URL`.

```bash
cd smart_door_app
flutter pub get
flutter build apk --release --no-tree-shake-icons --dart-define=API_BASE_URL=https://your-pi-hostname.ts.net
```

Sign in as an admin, open **Enroll Face** and enter a name. Select **Start Face Registration** with one person facing the Pi camera. After registration, the watcher reloads the saved embeddings.

Keep credentials, Firebase files, local addresses, databases, face data and APKs out of Git.

</details>
