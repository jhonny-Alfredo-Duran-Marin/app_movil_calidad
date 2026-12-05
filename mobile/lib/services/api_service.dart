import 'dart:convert';

import 'package:http/http.dart' as http;

import '../core/config/api_config.dart';
import '../models/contacto.dart';
import '../models/conversacion_resumen.dart';
import '../models/mensaje.dart';
import '../models/traduccion_response.dart';
import '../models/usuario_sesion.dart';

/// Excepción controlada para errores HTTP o de conectividad con la API FastAPI.
class ApiException implements Exception {
  final int statusCode;
  final String message;

  const ApiException(this.statusCode, this.message);

  @override
  String toString() => message;
}

/// Cliente REST para consumir mensajería, contactos y traducción LSB.
class ApiService {
  final String baseUrl;
  final http.Client _client;

  ApiService({
    String? baseUrl,
    http.Client? client,
  })  : baseUrl = baseUrl ?? ApiConfig.baseUrl,
        _client = client ?? http.Client();

  Uri _uri(String path, [Map<String, String>? queryParameters]) {
    final baseUri = baseUrl.isEmpty
        ? Uri.base.resolve(path)
        : Uri.parse('$baseUrl$path');
    if (queryParameters == null || queryParameters.isEmpty) {
      return baseUri;
    }
    return baseUri.replace(queryParameters: queryParameters);
  }

  Map<String, String> get _jsonHeaders => const {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      };

  String _extraerMensajeError(http.Response response) {
    try {
      final decoded = jsonDecode(response.body);
      if (decoded is Map<String, dynamic> && decoded['detail'] != null) {
        final detail = decoded['detail'];
        if (detail is String) {
          return detail;
        }
        if (detail is List && detail.isNotEmpty) {
          final first = detail.first;
          if (first is Map<String, dynamic> && first['msg'] != null) {
            return first['msg'].toString();
          }
        }
      }
    } catch (_) {
      // Si el cuerpo no es JSON, devolvemos un mensaje amigable.
    }
    return 'Error del servidor (HTTP ${response.statusCode}).';
  }

  /// Registra o recupera sesión con correo y nombre (sin número ni contraseña).
  Future<UsuarioSesion> accederPorCorreo({
    required String correo,
    required String nombre,
  }) async {
    try {
      final response = await _client.post(
        _uri('/api/v1/usuarios/acceso'),
        headers: _jsonHeaders,
        body: jsonEncode({
          'correo': correo.trim(),
          'nombre': nombre.trim(),
        }),
      );
      if (response.statusCode != 200) {
        throw ApiException(
          response.statusCode,
          _extraerMensajeError(response),
        );
      }
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      return UsuarioSesion.fromJson(data);
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(
        0,
        'Sin conexión con el servidor. Verifica tu red e intenta nuevamente.',
      );
    }
  }

  /// Busca contactos registrados por correo/nombre o lista disponibles si está vacío.
  Future<List<UsuarioContacto>> buscarUsuariosPorCorreo(
    String query, {
    int? excluirUsuarioId,
  }) async {
    try {
      final params = <String, String>{};
      final trimmed = query.trim();
      if (trimmed.isNotEmpty) {
        params['correo'] = trimmed;
      }
      if (excluirUsuarioId != null) {
        params['excluir_usuario_id'] = excluirUsuarioId.toString();
      }
      final response = await _client.get(
        _uri('/api/v1/usuarios/buscar', params),
        headers: const {'Accept': 'application/json'},
      );
      if (response.statusCode != 200) {
        throw ApiException(
          response.statusCode,
          _extraerMensajeError(response),
        );
      }
      final list = jsonDecode(response.body) as List<dynamic>;
      return list
          .map((item) => UsuarioContacto.fromJson(item as Map<String, dynamic>))
          .toList();
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(
        0,
        'No se pudo buscar contactos. Verifica tu conexión.',
      );
    }
  }

  /// Lista las conversaciones activas del usuario.
  Future<List<ConversacionResumen>> listarConversaciones(int usuarioId) async {
    try {
      final response = await _client.get(
        _uri('/api/v1/conversaciones/usuario/$usuarioId'),
        headers: const {'Accept': 'application/json'},
      );
      if (response.statusCode != 200) {
        throw ApiException(
          response.statusCode,
          _extraerMensajeError(response),
        );
      }
      final list = jsonDecode(response.body) as List<dynamic>;
      return list
          .map(
            (item) =>
                ConversacionResumen.fromJson(item as Map<String, dynamic>),
          )
          .toList();
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(
        0,
        'No se pudieron cargar tus conversaciones.',
      );
    }
  }

  /// Inicia o abre un chat 1 a 1 con el usuario correspondiente al correo.
  Future<ConversacionResumen> crearOAbrirConversacion({
    required int usuarioId,
    required String correoContacto,
  }) async {
    try {
      final response = await _client.post(
        _uri('/api/v1/conversaciones'),
        headers: _jsonHeaders,
        body: jsonEncode({
          'usuario_id': usuarioId,
          'correo_contacto': correoContacto.trim(),
        }),
      );
      if (response.statusCode != 200) {
        throw ApiException(
          response.statusCode,
          _extraerMensajeError(response),
        );
      }
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      return ConversacionResumen.fromJson(data);
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(
        0,
        'No se pudo abrir la conversación. Verifica la conexión.',
      );
    }
  }

  /// Obtiene el historial cronológico completo de una conversación.
  Future<List<Mensaje>> obtenerHistorial(int conversacionId) async {
    try {
      final response = await _client.get(
        _uri('/api/v1/mensajes/$conversacionId'),
        headers: const {'Accept': 'application/json'},
      );
      if (response.statusCode != 200) {
        throw ApiException(
          response.statusCode,
          _extraerMensajeError(response),
        );
      }
      final list = jsonDecode(response.body) as List<dynamic>;
      return list
          .map((item) => Mensaje.fromJson(item as Map<String, dynamic>))
          .toList();
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(
        0,
        'No se pudo cargar el historial de la conversación.',
      );
    }
  }

  /// Envía un mensaje de texto en el chat (y opcionalmente genera su clip LSB).
  Future<Mensaje> enviarMensajeTexto({
    required int conversacionId,
    required int remitenteId,
    required String texto,
    bool generarVideoLsb = true,
  }) async {
    try {
      final response = await _client.post(
        _uri('/api/v1/mensajes/texto'),
        headers: _jsonHeaders,
        body: jsonEncode({
          'conversacion_id': conversacionId,
          'remitente_id': remitenteId,
          'texto': texto.trim(),
          'generar_video_lsb': generarVideoLsb,
        }),
      );
      if (response.statusCode != 200) {
        throw ApiException(
          response.statusCode,
          _extraerMensajeError(response),
        );
      }
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      return Mensaje.fromJson(data);
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(
        0,
        'No se pudo enviar el mensaje. Intenta nuevamente.',
      );
    }
  }

  /// Envía un video grabado en lengua de señas mediante multipart/form-data.
  Future<Mensaje> enviarMensajeVideo({
    required int conversacionId,
    required int remitenteId,
    required List<int> videoBytes,
    required String filename,
    String textoOpcional = '',
  }) async {
    try {
      final request = http.MultipartRequest(
        'POST',
        _uri('/api/v1/mensajes/video'),
      );
      request.fields['conversacion_id'] = conversacionId.toString();
      request.fields['remitente_id'] = remitenteId.toString();
      request.fields['texto_opcional'] = textoOpcional.trim();
      request.files.add(
        http.MultipartFile.fromBytes(
          'video',
          videoBytes,
          filename: filename,
        ),
      );
      final streamed = await _client.send(request);
      final response = await http.Response.fromStream(streamed);
      if (response.statusCode != 200) {
        throw ApiException(
          response.statusCode,
          _extraerMensajeError(response),
        );
      }
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      return Mensaje.fromJson(data);
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(
        0,
        'No se pudo enviar el video. Verifica tu conexión.',
      );
    }
  }

  /// Hook de IA (fase siguiente): Traduce landmarks de manos a texto.
  Future<TraduccionTextoResult> traducirSenasATexto({
    required int conversacionId,
    required List<List<List<double>>> landmarks,
    int? remitenteId,
  }) async {
    try {
      final response = await _client.post(
        _uri('/api/v1/traduccion/senas-a-texto'),
        headers: _jsonHeaders,
        body: jsonEncode({
          'conversacion_id': conversacionId,
          'landmarks': landmarks,
          'remitente_id': ?remitenteId,
        }),
      );
      if (response.statusCode != 200) {
        throw ApiException(
          response.statusCode,
          _extraerMensajeError(response),
        );
      }
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      return TraduccionTextoResult.fromJson(data);
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(
        0,
        'No se pudo enviar la captura de señas. Verifica la conexión.',
      );
    }
  }

  /// Hook de IA/FFmpeg: Convierte texto en español a clip .mp4 LSB.
  Future<TraduccionVideoResult> traducirTextoAVideo({
    required int conversacionId,
    required String texto,
    int? remitenteId,
  }) async {
    try {
      final response = await _client.post(
        _uri('/api/v1/traduccion/texto-a-video'),
        headers: _jsonHeaders,
        body: jsonEncode({
          'conversacion_id': conversacionId,
          'texto': texto.trim(),
          'remitente_id': ?remitenteId,
        }),
      );
      if (response.statusCode != 200) {
        throw ApiException(
          response.statusCode,
          _extraerMensajeError(response),
        );
      }
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      return TraduccionVideoResult.fromJson(data);
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(
        0,
        'No se pudo generar el video en LSB. Intenta nuevamente.',
      );
    }
  }
}
