import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';

import 'core/theme/wcag_theme.dart';
import 'models/usuario_sesion.dart';
import 'screens/acceso_correo_screen.dart';
import 'screens/lista_chats_screen.dart';
import 'services/api_service.dart';
import 'services/session_storage.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const ComunicacionLsbApp());
}

class _AppScrollBehavior extends MaterialScrollBehavior {
  const _AppScrollBehavior();

  @override
  Set<PointerDeviceKind> get dragDevices => const {
        PointerDeviceKind.touch,
        PointerDeviceKind.mouse,
        PointerDeviceKind.trackpad,
        PointerDeviceKind.stylus,
        PointerDeviceKind.unknown,
      };
}

/// Aplicación principal de Comunicación Bidireccional en LSB.
class ComunicacionLsbApp extends StatefulWidget {
  final ApiService? apiService;
  final SessionStorage? sessionStorage;

  const ComunicacionLsbApp({
    super.key,
    this.apiService,
    this.sessionStorage,
  });

  @override
  State<ComunicacionLsbApp> createState() => _ComunicacionLsbAppState();
}

class _ComunicacionLsbAppState extends State<ComunicacionLsbApp> {
  late final ApiService _apiService;
  late final SessionStorage _sessionStorage;
  late final Future<UsuarioSesion?> _sesionFuture;

  @override
  void initState() {
    super.initState();
    _apiService = widget.apiService ?? ApiService();
    _sessionStorage = widget.sessionStorage ?? SessionStorage();
    _sesionFuture = _sessionStorage.cargarSesion();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Comunicación Bidireccional LSB',
      debugShowCheckedModeBanner: false,
      scrollBehavior: const _AppScrollBehavior(),
      theme: WcagTheme.buildTheme(),
      home: FutureBuilder<UsuarioSesion?>(
        future: _sesionFuture,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const Scaffold(
              body: Center(child: CircularProgressIndicator()),
            );
          }
          final sesion = snapshot.data;
          if (sesion != null) {
            return ListaChatsScreen(
              sesion: sesion,
              apiService: _apiService,
              sessionStorage: _sessionStorage,
            );
          }
          return AccesoCorreoScreen(
            apiService: _apiService,
            sessionStorage: _sessionStorage,
          );
        },
      ),
    );
  }
}
