# Smart Door for Android

The Flutter app displays the door state, receives visitor alerts and lets residents approve or reject entry. Admins can also manage accounts and enroll a person using the Raspberry Pi camera.

[Screen previews](../README.md#android-app) · [Backend setup](../README.md#run-the-prototype) · [Widget tests](../docs/testing.md#flutter)

## Run locally

1. Connect the phone and Pi to the same restricted Tailscale network.
2. Place the Firebase Android configuration at `android/app/google-services.json`. Keep this file out of Git.
3. Start in `smart_door_app/`. Replace the example origin with the private HTTPS origin used by the backend. Omit the trailing slash.

```bash
flutter pub get
flutter test
flutter run --dart-define=API_BASE_URL=https://your-pi-hostname.ts.net
```

## Build an APK

```bash
flutter build apk --release --no-tree-shake-icons --dart-define=API_BASE_URL=https://your-pi-hostname.ts.net
```

The API origin is embedded at build time. Keep configured APKs private. The [API configuration](lib/config/api_config.dart) also derives the WebSocket URL from this origin.
