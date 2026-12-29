# Testing the smart door

[Project overview](../README.md) · [Wiring](hardware.md) · [API reference](api.md)

Start from a clean checkout on a development machine. No Raspberry Pi, Firebase account, phone, real face images or live door is required. Run the backend and Flutter commands from separate terminals at the repository root.

## Python

Use Python 3.11 on a development computer without the Pi GPIO driver. The test environment pins the bcrypt version used with the existing Passlib dependency.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt "bcrypt==4.0.1" "httpx==0.28.1"
python test_auth_system.py
python -m unittest -v test_door_flows test_face_watcher
```

On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1` instead of `source`.

| Suite | What it checks | Boundaries |
| --- | --- | --- |
| [Authentication and accounts](../backend/test_auth_system.py) | Login, logout, concurrent sign-in restrictions, admin resets, two-admin limit and member permissions | FastAPI test client and a temporary SQLite file |
| [Door, doorbell and enrollment](../backend/test_door_flows.py) | Approval, rejection, repeat decisions, internal token checks when configured, lock transitions, doorbell timing, missing camera frame, enrollment permissions and coordinate scaling | In-memory SQLite, generated images, simulated GPIO, notifications, face features and clock |
| [Camera loop](../backend/test_face_watcher.py) | No face, closest of two matches, unknown-face cooldown and enrollment pause | Real watcher control flow with simulated camera frames, distances, time and HTTP requests |

The tests replace hardware calls and delays with controlled inputs.

- **Relock.** The controller requests a HIGH output, a seven-second delay and a LOW output, in that order.
- **Unknown face.** Observations at 0, 29 and 30 seconds should trigger alerts on the first and third observations only.
- **Doorbell.** Presses at 0, 14 and 15 seconds should sound the buzzer every time. Only the first and third presses start alert workers. Holding the button down does not generate another alert.
- **Missing camera frame.** The backend creates a pending doorbell alert with a plain placeholder JPEG. The test checks the WebSocket event and the push notification request without sending either to a real device.

## Flutter

Use the project's locked dependencies. The local preview and test run used Flutter 3.47.0.

```bash
cd smart_door_app
flutter pub get
flutter test
```

The [widget tests](../smart_door_app/test/widget_test.dart) cover sign-in labels, roles and door state. [Enrollment tests](../smart_door_app/test/enroll_face_test.dart) check URL construction, timestamps, input validation and the authorized-person list. [Door control tests](../smart_door_app/test/door_controls_test.dart) check both current roles, enabled actions and the loading state.

## Measuring the physical prototype

The automated suite checks software behavior. Use the following procedure to measure recognition, physical timing and delivery to a phone.

1. Use a supervised bench setup with consenting participants. Keep the threshold fixed for a run. Record lighting, distance, camera angle and the number of enrolled identities.
2. Use separate enrollment and test captures. Count each approach once, including cases in which no face is detected. Record whether the expected identity was selected and whether the bolt actually moved.
3. Report the number of successful and failed attempts for enrolled and unfamiliar participants separately. Count incorrect identities separately from rejected entries. Record missed detections so they remain visible in the results.
4. Time the physical release and return of the bolt. With a phone on a different network, time a doorbell press to the displayed alert and verify both approval and rejection.

| Measure | Calculation |
| --- | --- |
| Correct recognition rate | Enrolled attempts with the correct identity and unlock / all enrolled attempts |
| False rejection rate | Enrolled attempts denied / all enrolled attempts |
| False acceptance rate | Unfamiliar attempts that automatically unlocked / all unfamiliar attempts |
| Notification delay | Time the phone displays an alert minus the time of the button press |

Keep physical results separate from simulated tests. Share aggregate measurements without names, photos, tokens or device addresses.
