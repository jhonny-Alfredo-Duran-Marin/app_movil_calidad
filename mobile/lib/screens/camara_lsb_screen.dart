import 'package:camera/camera.dart';
import 'package:flutter/material.dart';

import '../core/theme/wcag_theme.dart';
import '../services/api_service.dart';

/// Pantalla de grabación de video en señas conectado al traductor IA LSB (58 clases).
class CamaraLsbScreen extends StatefulWidget {
  final int conversacionId;
  final int remitenteId;
  final ApiService apiService;
  final bool enableCameraInit;

  const CamaraLsbScreen({
    super.key,
    required this.conversacionId,
    required this.remitenteId,
    required this.apiService,
    this.enableCameraInit = true,
  });

  @override
  State<CamaraLsbScreen> createState() => _CamaraLsbScreenState();
}

class _CamaraLsbScreenState extends State<CamaraLsbScreen> {
  final TextEditingController _descripcionController = TextEditingController();
  CameraController? _cameraController;
  bool _camaraLista = false;
  bool _grabando = false;
  bool _enviando = false;
  String? _avisoCamara;
  String? _errorMensaje;

  @override
  void initState() {
    super.initState();
    if (widget.enableCameraInit) {
      _inicializarCamara();
    }
  }

  Future<void> _inicializarCamara() async {
    try {
      final camaras = await availableCameras();
      if (camaras.isEmpty) {
        if (!mounted) return;
        setState(() {
          _avisoCamara =
              'No se detectó cámara disponible en este navegador o dispositivo.';
        });
        return;
      }
      final frontal = camaras.firstWhere(
        (c) => c.lensDirection == CameraLensDirection.front,
        orElse: () => camaras.first,
      );
      final controller = CameraController(
        frontal,
        ResolutionPreset.medium,
        enableAudio: false,
      );
      await controller.initialize();
      if (!mounted) {
        await controller.dispose();
        return;
      }
      setState(() {
        _cameraController = controller;
        _camaraLista = true;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _avisoCamara =
            'Cámara bloqueada (en navegador móvil HTTP se requiere HTTPS o usar el APK). '
            'Puedes usar el envío de prueba abajo para verificar el chat.';
      });
    }
  }

  @override
  void dispose() {
    _descripcionController.dispose();
    _cameraController?.dispose();
    super.dispose();
  }

  void _mostrarSenasSoportadas() {
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('58 señas LSB soportadas por la IA'),
        content: const SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                'Palabras cotidianas y Bolivia:',
                style: TextStyle(fontWeight: FontWeight.w800),
              ),
              SizedBox(height: 4),
              Text(
                'HOLA, BUENOS DIAS, GRACIAS, POR FAVOR, YO, MI, NOMBRE, ES, '
                'TRABAJO, VIVO, ABOGADO, DOCTOR, ELECTRICISTA, POLICIA, '
                'PRESIDENTE, PROFESOR, LA PAZ, SUCRE, COCHABAMBA.',
              ),
              SizedBox(height: 12),
              Text(
                'Alfabeto dactilológico LSB:',
                style: TextStyle(fontWeight: FontWeight.w800),
              ),
              SizedBox(height: 4),
              Text(
                'A, B, C, D, E, F, G, H, I, J, K, L, LL, M, N, Ñ, O, P, Q, R, '
                'S, T, U, V, W, X, Y, Z.',
              ),
              SizedBox(height: 12),
              Text(
                'Números:',
                style: TextStyle(fontWeight: FontWeight.w800),
              ),
              SizedBox(height: 4),
              Text('1, 2, 3, 4, 5, 6, 7, 8, 9, 10.'),
            ],
          ),
        ),
        actions: [
          ElevatedButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Cerrar'),
          ),
        ],
      ),
    );
  }

  Future<void> _alternarGrabacion() async {
    final controller = _cameraController;
    if (controller == null || _enviando) return;

    if (!_grabando) {
      setState(() {
        _errorMensaje = null;
      });
      try {
        await controller.startVideoRecording();
        if (!mounted) return;
        setState(() {
          _grabando = true;
        });
      } catch (_) {
        if (!mounted) return;
        setState(() {
          _errorMensaje = 'No se pudo iniciar la grabación de video.';
        });
      }
      return;
    }

    setState(() {
      _grabando = false;
      _enviando = true;
    });

    try {
      final xfile = await controller.stopVideoRecording();
      final bytes = await xfile.readAsBytes();
      final filename = xfile.name.isNotEmpty ? xfile.name : 'sena.mp4';
      await widget.apiService.enviarMensajeVideo(
        conversacionId: widget.conversacionId,
        remitenteId: widget.remitenteId,
        videoBytes: bytes,
        filename: filename,
        textoOpcional: _descripcionController.text,
      );
      if (!mounted) return;
      Navigator.of(context).pop(true);
    } on ApiException catch (exc) {
      if (!mounted) return;
      setState(() {
        _errorMensaje = exc.message;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _errorMensaje = 'Error al detener o enviar el video grabado.';
      });
    } finally {
      if (mounted) {
        setState(() {
          _enviando = false;
        });
      }
    }
  }

  Future<void> _enviarPruebaSinCamara() async {
    if (_enviando) return;
    setState(() {
      _enviando = true;
      _errorMensaje = null;
    });
    try {
      final texto = _descripcionController.text.trim();
      await widget.apiService.enviarMensajeTexto(
        conversacionId: widget.conversacionId,
        remitenteId: widget.remitenteId,
        texto: texto.isEmpty ? 'Hola' : texto,
        generarVideoLsb: true,
      );
      if (!mounted) return;
      Navigator.of(context).pop(true);
    } on ApiException catch (exc) {
      if (!mounted) return;
      setState(() {
        _errorMensaje = exc.message;
      });
    } finally {
      if (mounted) {
        setState(() {
          _enviando = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Grabar Video en Señas'),
        actions: [
          IconButton(
            tooltip: 'Ver las 58 señas soportadas por la IA',
            onPressed: _mostrarSenasSoportadas,
            icon: const Icon(Icons.info_outline),
          ),
        ],
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              SizedBox(
                height: 300,
                child: Container(
                  decoration: BoxDecoration(
                    color: const Color(0xFF0F172A),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(
                      color: _grabando
                          ? WcagTheme.errorAltoContraste
                          : WcagTheme.guiaManosVerde,
                      width: 4,
                    ),
                  ),
                  child: Stack(
                    alignment: Alignment.center,
                    children: [
                      if (_camaraLista && _cameraController != null)
                        ClipRRect(
                          borderRadius: BorderRadius.circular(12),
                          child: CameraPreview(_cameraController!),
                        )
                      else
                        Padding(
                          padding: const EdgeInsets.all(24),
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(
                                Icons.videocam_off_outlined,
                                size: 68,
                                color: Colors.white,
                              ),
                              const SizedBox(height: 12),
                              Text(
                                _avisoCamara ??
                                    'Inicializando cámara frontal...',
                                textAlign: TextAlign.center,
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 16,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                            ],
                          ),
                        ),
                      if (_grabando)
                        Positioned(
                          top: 16,
                          child: Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 14,
                              vertical: 6,
                            ),
                            decoration: BoxDecoration(
                              color: WcagTheme.errorAltoContraste,
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: const Text(
                              'GRABANDO SEÑA...',
                              style: TextStyle(
                                color: Colors.white,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                          ),
                        ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 10),
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                decoration: BoxDecoration(
                  color: WcagTheme.secundarioCamara,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: const Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Icon(Icons.auto_awesome, color: Colors.white, size: 18),
                    SizedBox(width: 8),
                    Text(
                      'IA LSB activa (58 señas)',
                      style: TextStyle(
                        color: Colors.white,
                        fontWeight: FontWeight.w800,
                        fontSize: 14,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: _descripcionController,
                maxLength: 120,
                decoration: const InputDecoration(
                  labelText: 'Texto manual opcional (vacío = traduce la IA)',
                  hintText: 'Déjalo vacío para traducción automática',
                ),
              ),
              if (_errorMensaje != null) ...[
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: WcagTheme.errorAltoContraste,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(
                    _errorMensaje!,
                    style: const TextStyle(
                      color: Colors.white,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
              const SizedBox(height: 10),
              if (_camaraLista)
                ElevatedButton.icon(
                  onPressed: _enviando ? null : _alternarGrabacion,
                  icon: Icon(
                    _grabando ? Icons.stop : Icons.fiber_manual_record,
                  ),
                  label: Text(
                    _enviando
                        ? 'Analizando señas con IA...'
                        : _grabando
                            ? 'Detener y Traducir Video'
                            : 'Iniciar Grabación',
                  ),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: _grabando
                        ? WcagTheme.errorAltoContraste
                        : WcagTheme.secundarioCamara,
                    minimumSize: const Size(double.infinity, 56),
                  ),
                )
              else
                ElevatedButton.icon(
                  onPressed: _enviando ? null : _enviarPruebaSinCamara,
                  icon: const Icon(Icons.send),
                  label: Text(
                    _enviando
                        ? 'Enviando...'
                        : 'Enviar mensaje de seña (prueba)',
                  ),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: WcagTheme.secundarioCamara,
                    minimumSize: const Size(double.infinity, 56),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
