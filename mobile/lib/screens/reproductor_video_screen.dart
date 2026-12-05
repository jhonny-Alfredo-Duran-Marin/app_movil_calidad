import 'package:flutter/material.dart';
import 'package:video_player/video_player.dart';

import '../core/config/api_config.dart';
import '../core/theme/wcag_theme.dart';

/// Pantalla 3B (CU-04): Reproductor en bucle accesible para clips en LSB.
class ReproductorVideoScreen extends StatefulWidget {
  final String urlVideo;
  final String textoOriginal;
  final List<String> glosas;
  final bool autoInitVideo;

  const ReproductorVideoScreen({
    super.key,
    required this.urlVideo,
    required this.textoOriginal,
    this.glosas = const [],
    this.autoInitVideo = true,
  });

  @override
  State<ReproductorVideoScreen> createState() => _ReproductorVideoScreenState();
}

class _ReproductorVideoScreenState extends State<ReproductorVideoScreen> {
  VideoPlayerController? _controller;
  bool _cargando = true;
  String? _errorCarga;

  @override
  void initState() {
    super.initState();
    if (widget.autoInitVideo) {
      _cargarVideo();
    } else {
      _cargando = false;
    }
  }

  Future<void> _cargarVideo() async {
    setState(() {
      _cargando = true;
      _errorCarga = null;
    });

    await _controller?.dispose();
    _controller = null;

    try {
      final fullUrl = ApiConfig.resolveMediaUrl(widget.urlVideo);
      final controller = VideoPlayerController.networkUrl(Uri.parse(fullUrl));
      await controller.initialize();
      await controller.setLooping(true);
      await controller.play();
      if (!mounted) {
        await controller.dispose();
        return;
      }
      setState(() {
        _controller = controller;
        _cargando = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _cargando = false;
        _errorCarga =
            'No se pudo cargar el clip de señas. Verifica la conexión.';
      });
    }
  }

  @override
  void dispose() {
    _controller?.dispose();
    super.dispose();
  }

  Future<void> _alternarReproduccion() async {
    final controller = _controller;
    if (controller == null) return;
    if (controller.value.isPlaying) {
      await controller.pause();
    } else {
      await controller.play();
    }
    if (mounted) {
      setState(() {});
    }
  }

  Future<void> _reiniciarVideo() async {
    final controller = _controller;
    if (controller == null) return;
    await controller.seekTo(Duration.zero);
    await controller.play();
    if (mounted) {
      setState(() {});
    }
  }

  @override
  Widget build(BuildContext context) {
    final estaReproduciendo = _controller?.value.isPlaying ?? false;

    return Scaffold(
      appBar: AppBar(title: const Text('Respuesta en Señas (LSB)')),
      body: SafeArea(
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              SizedBox(
                height: 320,
                child: Container(
                  decoration: BoxDecoration(
                    color: const Color(0xFF0F172A),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: WcagTheme.primario, width: 3),
                  ),
                  child: Center(
                    child: _cargando
                        ? const CircularProgressIndicator(color: Colors.white)
                        : _errorCarga != null
                            ? Padding(
                                padding: const EdgeInsets.all(20),
                                child: Column(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    const Icon(
                                      Icons.error_outline,
                                      size: 56,
                                      color: Colors.white,
                                    ),
                                    const SizedBox(height: 12),
                                    Text(
                                      _errorCarga!,
                                      textAlign: TextAlign.center,
                                      style: const TextStyle(
                                        color: Colors.white,
                                        fontSize: 16,
                                        fontWeight: FontWeight.w700,
                                      ),
                                    ),
                                    const SizedBox(height: 16),
                                    ElevatedButton(
                                      onPressed: _cargarVideo,
                                      child: const Text('Reintentar carga'),
                                    ),
                                  ],
                                ),
                              )
                            : _controller != null &&
                                    _controller!.value.isInitialized
                                ? AspectRatio(
                                    aspectRatio:
                                        _controller!.value.aspectRatio,
                                    child: VideoPlayer(_controller!),
                                  )
                                : const Icon(
                                    Icons.smart_display,
                                    size: 80,
                                    color: Colors.white,
                                  ),
                  ),
                ),
              ),
              const SizedBox(height: 16),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: WcagTheme.superficie,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: WcagTheme.primario, width: 1.5),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Texto: ${widget.textoOriginal}',
                      style: const TextStyle(
                        color: WcagTheme.textoOscuro,
                        fontSize: 18,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    if (widget.glosas.isNotEmpty) ...[
                      const SizedBox(height: 6),
                      Text(
                        'Glosas LSB: ${widget.glosas.join(' · ')}',
                        style: const TextStyle(
                          color: WcagTheme.primario,
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: ElevatedButton.icon(
                      onPressed: _controller == null ? null : _alternarReproduccion,
                      icon: Icon(
                        estaReproduciendo ? Icons.pause : Icons.play_arrow,
                      ),
                      label: Text(estaReproduciendo ? 'Pausar' : 'Reanudar'),
                      style: ElevatedButton.styleFrom(
                        minimumSize: const Size(WcagTheme.minTouchTarget, 52),
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: _controller == null ? null : _reiniciarVideo,
                      icon: const Icon(Icons.replay),
                      label: const Text('Reiniciar'),
                      style: OutlinedButton.styleFrom(
                        minimumSize: const Size(WcagTheme.minTouchTarget, 52),
                      ),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
