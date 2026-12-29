/// api_config.dart — Central configuration for API URL
/// Pass --dart-define=API_BASE_URL=https://your-pi-hostname.ts.net when building
library;

class ApiConfig {
  /// Production (Tailscale HTTPS): set via --dart-define=API_BASE_URL=...
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://your-pi-hostname.ts.net',
  );

  static String get httpBase => baseUrl;
  static String get wsBase => baseUrl.replaceFirst('https', 'wss').replaceFirst('http', 'ws');

  // Endpoints
  static String get login => '$httpBase/auth/login';
  static String get me => '$httpBase/auth/me';
  static String get setupPin => '$httpBase/auth/setup-pin';
  static String get verifyPin => '$httpBase/auth/verify-pin';
  static String get setupTotp => '$httpBase/auth/setup-totp';
  static String get logout => '$httpBase/auth/logout';
  static String resetUserSession(int id) => '$httpBase/users/$id/reset-session';

  static String get doorStatus => '$httpBase/door/status';
  static String get doorLock => '$httpBase/door/lock';
  static String get doorUnlock => '$httpBase/door/unlock';

  static String get alerts => '$httpBase/alerts';
  static String get requestAccess => '$httpBase/alerts/request-access';
  static String alertApprove(int id) => '$httpBase/alerts/$id/approve';
  static String alertReject(int id) => '$httpBase/alerts/$id/reject';

  static String get logs => '$httpBase/logs';
  static String get persons => '$httpBase/persons';
  static String get enrollStart => '$httpBase/persons/enroll/start';
  static String get enrollStop => '$httpBase/persons/enroll/stop';
  static String get enrollFrame => '$httpBase/persons/enroll/frame';
  static String get enrollScan => '$httpBase/persons/enroll/scan';
  static String get users => '$httpBase/users';

  static String imageUrl(String filename) => '$httpBase/images/$filename';
  static String get wsEndpoint => '$wsBase/ws';
}
