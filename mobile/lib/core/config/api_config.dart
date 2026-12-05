import 'package:flutter/foundation.dart';

/// Configuración centralizada de conexión HTTP y WebSocket con FastAPI.
class ApiConfig {
  static const String _envBaseUrl = String.fromEnvironment('API_BASE_URL');

  /// URL base resuelta según el entorno de ejecución (Web proxy o Android).
  static String get baseUrl {
    if (_envBaseUrl.isNotEmpty) {
      return _envBaseUrl.endsWith('/')
          ? _envBaseUrl.substring(0, _envBaseUrl.length - 1)
          : _envBaseUrl;
    }
    if (kIsWeb) {
      return '';
    }
    return 'http://10.0.2.2:8000';
  }

  /// Convierte rutas relativas `/static/...` en URLs accesibles desde PC o móvil.
  static String resolveMediaUrl(String pathOrUrl) {
    if (pathOrUrl.startsWith('http://') || pathOrUrl.startsWith('https://')) {
      return pathOrUrl;
    }
    final normalized = pathOrUrl.startsWith('/') ? pathOrUrl : '/$pathOrUrl';
    if (baseUrl.isEmpty) {
      return Uri.base.resolve(normalized).toString();
    }
    return '$baseUrl$normalized';
  }

  /// Resuelve una ruta `/ws/...` hacia `ws://` o `wss://`.
  static String resolveWebSocketUrl(String path, {String? overrideBaseUrl}) {
    final normalized = path.startsWith('/') ? path : '/$path';
    final effectiveBase = overrideBaseUrl ?? baseUrl;

    if (effectiveBase.isEmpty) {
      final origin = Uri.base;
      if (origin.scheme == 'http' || origin.scheme == 'https') {
        final wsScheme = origin.scheme == 'https' ? 'wss' : 'ws';
        return origin.replace(scheme: wsScheme, path: normalized, query: null).toString();
      }
      return 'ws://localhost:8000$normalized';
    }

    final parsed = Uri.parse(effectiveBase);
    final wsScheme = parsed.scheme == 'https' ? 'wss' : 'ws';
    return parsed.replace(scheme: wsScheme, path: normalized, query: null).toString();
  }
}
