import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../models/usuario_sesion.dart';

/// Persistencia local de la sesión simplificada del usuario.
class SessionStorage {
  static const String _sessionKey = 'lsb_usuario_sesion';

  Future<void> guardarSesion(UsuarioSesion sesion) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_sessionKey, jsonEncode(sesion.toJson()));
  }

  Future<UsuarioSesion?> cargarSesion() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_sessionKey);
    if (raw == null || raw.isEmpty) {
      return null;
    }
    try {
      final decoded = jsonDecode(raw) as Map<String, dynamic>;
      return UsuarioSesion.fromJson(decoded);
    } catch (_) {
      return null;
    }
  }

  Future<void> limpiarSesion() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_sessionKey);
  }
}
