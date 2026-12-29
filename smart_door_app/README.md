# SmartDoor Companion App (`smart_door_app`)

Flutter mobile client for the **IoT Smart Door Security System**.

## Setup & Build

1. Place your Firebase Android config at `android/app/google-services.json` (ignored by git).
2. Install dependencies and build with your Raspberry Pi Tailscale URL:

```bash
flutter pub get
flutter build apk --release --no-tree-shake-icons --dart-define=API_BASE_URL=https://your-pi-hostname.ts.net
```

See the root [README.md](../README.md) for backend setup, GPIO wiring, API endpoints, and Tailscale requirements.
