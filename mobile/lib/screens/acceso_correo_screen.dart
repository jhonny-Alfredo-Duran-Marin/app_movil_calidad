import 'package:flutter/material.dart';

import '../core/theme/wcag_theme.dart';
import '../services/api_service.dart';
import '../services/session_storage.dart';
import 'lista_chats_screen.dart';

/// Pantalla 1 (CU-01): Registro e ingreso con nombre y correo (sin número).
class AccesoCorreoScreen extends StatefulWidget {
  final ApiService apiService;
  final SessionStorage? sessionStorage;

  const AccesoCorreoScreen({
    super.key,
    required this.apiService,
    this.sessionStorage,
  });

  @override
  State<AccesoCorreoScreen> createState() => _AccesoCorreoScreenState();
}

class _AccesoCorreoScreenState extends State<AccesoCorreoScreen> {
  static final RegExp _emailRegex = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

  final TextEditingController _nombreController = TextEditingController();
  final TextEditingController _correoController = TextEditingController();
  bool _cargando = false;
  String? _errorNombre;
  String? _errorCorreo;
  String? _errorRed;

  @override
  void dispose() {
    _nombreController.dispose();
    _correoController.dispose();
    super.dispose();
  }

  Future<void> _ingresar() async {
    final nombre = _nombreController.text.trim();
    final correo = _correoController.text.trim();

    String? errNombre;
    String? errCorreo;
    if (nombre.isEmpty) {
      errNombre = 'Ingrese su nombre';
    }
    if (correo.isEmpty || !_emailRegex.hasMatch(correo)) {
      errCorreo = 'Ingrese un correo electrónico válido';
    }

    if (errNombre != null || errCorreo != null) {
      setState(() {
        _errorNombre = errNombre;
        _errorCorreo = errCorreo;
        _errorRed = null;
      });
      return;
    }

    setState(() {
      _cargando = true;
      _errorNombre = null;
      _errorCorreo = null;
      _errorRed = null;
    });

    try {
      final sesion = await widget.apiService.accederPorCorreo(
        correo: correo,
        nombre: nombre,
      );
      if (widget.sessionStorage != null) {
        await widget.sessionStorage!.guardarSesion(sesion);
      }
      if (!mounted) return;
      await Navigator.of(context).pushReplacement(
        MaterialPageRoute<void>(
          builder: (_) => ListaChatsScreen(
            sesion: sesion,
            apiService: widget.apiService,
            sessionStorage: widget.sessionStorage,
          ),
        ),
      );
    } on ApiException catch (exc) {
      if (!mounted) return;
      setState(() {
        _errorRed = exc.message;
      });
    } finally {
      if (mounted) {
        setState(() {
          _cargando = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Comunicación LSB')),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Icon(
                    Icons.sign_language,
                    size: 72,
                    color: WcagTheme.primario,
                  ),
                  const SizedBox(height: 16),
                  Text(
                    'Comunicación LSB',
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.headlineMedium,
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Mensajería accesible en Lengua de Señas Boliviana. '
                    'Regístrate solo con tu nombre y correo (sin teléfono).',
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.bodyLarge,
                  ),
                  const SizedBox(height: 24),
                  TextField(
                    key: const Key('campo_nombre'),
                    controller: _nombreController,
                    textInputAction: TextInputAction.next,
                    decoration: InputDecoration(
                      labelText: 'Ingresa tu nombre',
                      hintText: 'Ej.: Ana Pérez',
                      prefixIcon: const Icon(Icons.person_outline),
                      errorText: _errorNombre,
                    ),
                  ),
                  const SizedBox(height: 16),
                  TextField(
                    key: const Key('campo_correo'),
                    controller: _correoController,
                    keyboardType: TextInputType.emailAddress,
                    textInputAction: TextInputAction.done,
                    onSubmitted: (_) => _ingresar(),
                    decoration: InputDecoration(
                      labelText: 'Ingresa tu correo electrónico',
                      hintText: 'ejemplo@correo.com',
                      prefixIcon: const Icon(Icons.email_outlined),
                      errorText: _errorCorreo,
                    ),
                  ),
                  const SizedBox(height: 20),
                  ElevatedButton(
                    onPressed: _cargando ? null : _ingresar,
                    child: _cargando
                        ? const SizedBox(
                            height: 22,
                            width: 22,
                            child: CircularProgressIndicator(
                              strokeWidth: 2.5,
                              color: Colors.white,
                            ),
                          )
                        : const Text('Continuar'),
                  ),
                  if (_errorRed != null) ...[
                    const SizedBox(height: 16),
                    Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: WcagTheme.errorAltoContraste,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Text(
                            _errorRed!,
                            style: const TextStyle(
                              color: Colors.white,
                              fontWeight: FontWeight.w700,
                              fontSize: 15,
                            ),
                          ),
                          const SizedBox(height: 10),
                          OutlinedButton(
                            onPressed: _cargando ? null : _ingresar,
                            style: OutlinedButton.styleFrom(
                              foregroundColor: Colors.white,
                              side: const BorderSide(
                                color: Colors.white,
                                width: 2,
                              ),
                            ),
                            child: const Text('Reintentar'),
                          ),
                        ],
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
