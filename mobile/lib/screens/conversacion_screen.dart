import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import '../core/config/api_config.dart';
import '../core/theme/wcag_theme.dart';
import '../models/conversacion_resumen.dart';
import '../models/mensaje.dart';
import '../models/usuario_sesion.dart';
import '../services/api_service.dart';
import '../widgets/grabar_senas_button_widget.dart';
import '../widgets/mensaje_burbuja_widget.dart';
import 'camara_lsb_screen.dart';
import 'reproductor_video_screen.dart';

/// Chat 1 a 1 en tiempo real (WebSockets) con texto, video en señas e IA LSB.
class ConversacionScreen extends StatefulWidget {
  final UsuarioSesion sesion;
  final ConversacionResumen conversacion;
  final ApiService apiService;
  final bool autoLoadHistorial;
  final bool enableWebSocket;

  const ConversacionScreen({
    super.key,
    required this.sesion,
    required this.conversacion,
    required this.apiService,
    this.autoLoadHistorial = true,
    this.enableWebSocket = true,
  });

  @override
  State<ConversacionScreen> createState() => _ConversacionScreenState();
}

class _ConversacionScreenState extends State<ConversacionScreen> {
  static const int _maxCaracteres = 120;

  final TextEditingController _textoController = TextEditingController();
  final ScrollController _scrollController = ScrollController();
  List<Mensaje> _mensajes = const [];
  bool _cargandoHistorial = false;
  bool _enviandoTexto = false;
  bool _contactoEnLinea = false;
  String _estadoConexion = 'Conectando...';
  String? _errorMensaje;

  WebSocketChannel? _wsChannel;
  StreamSubscription<dynamic>? _wsSubscription;
  Timer? _pingTimer;
  Timer? _reconnectTimer;
  bool _disposed = false;

  @override
  void initState() {
    super.initState();
    _textoController.addListener(_onTextoChanged);
    if (widget.autoLoadHistorial) {
      _cargarHistorial();
    }
    if (widget.enableWebSocket) {
      _conectarWebSocket();
    } else {
      _estadoConexion = widget.conversacion.contactoCorreo;
    }
  }

  void _onTextoChanged() {
    if (mounted) {
      setState(() {});
    }
  }

  @override
  void dispose() {
    _disposed = true;
    _pingTimer?.cancel();
    _reconnectTimer?.cancel();
    _wsSubscription?.cancel();
    _wsChannel?.sink.close();
    _textoController.removeListener(_onTextoChanged);
    _textoController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _conectarWebSocket() {
    if (_disposed || !widget.enableWebSocket) return;
    _pingTimer?.cancel();
    _reconnectTimer?.cancel();
    _wsSubscription?.cancel();
    _wsChannel?.sink.close();

    if (mounted) {
      setState(() {
        _estadoConexion = 'Conectando...';
      });
    }

    try {
      final wsUrl = ApiConfig.resolveWebSocketUrl(
        '/ws/chat/${widget.conversacion.conversacionId}/${widget.sesion.usuarioId}',
      );
      final channel = WebSocketChannel.connect(Uri.parse(wsUrl));
      _wsChannel = channel;
      _wsSubscription = channel.stream.listen(
        _procesarEventoWs,
        onError: (_) => _programarReconexion(),
        onDone: _programarReconexion,
      );
      _pingTimer = Timer.periodic(const Duration(seconds: 25), (_) {
        try {
          _wsChannel?.sink.add('ping');
        } catch (_) {
          _programarReconexion();
        }
      });
    } catch (_) {
      _programarReconexion();
    }
  }

  void _procesarEventoWs(dynamic raw) {
    if (_disposed || !mounted) return;
    try {
      final data = jsonDecode(raw.toString()) as Map<String, dynamic>;
      final evento = data['evento'] as String?;

      if (evento == 'conectado') {
        final enLinea = (data['usuarios_en_linea'] as List<dynamic>?) ?? [];
        final contactoActivo = enLinea.any(
          (id) => id == widget.conversacion.contactoId,
        );
        setState(() {
          _contactoEnLinea = contactoActivo;
          _estadoConexion = contactoActivo ? 'En línea' : 'Conectado';
        });
      } else if (evento == 'estado_conexion') {
        if (data['usuario_id'] == widget.conversacion.contactoId) {
          final activo = (data['en_linea'] as bool?) ?? false;
          setState(() {
            _contactoEnLinea = activo;
            _estadoConexion = activo ? 'En línea' : 'Conectado';
          });
        }
      } else if (evento == 'nuevo_mensaje') {
        final payloadMsg = data['mensaje'];
        if (payloadMsg is Map<String, dynamic>) {
          final nuevo = Mensaje.fromJson(payloadMsg);
          if (!_mensajes.any((m) => m.id == nuevo.id)) {
            setState(() {
              _mensajes = [..._mensajes, nuevo];
            });
            _scrollAlFinal();
          }
        }
      }
    } catch (_) {
      // Ignoramos tramas no JSON o desconocidas sin cerrar el canal.
    }
  }

  void _programarReconexion() {
    if (_disposed || !widget.enableWebSocket || !mounted) return;
    _pingTimer?.cancel();
    setState(() {
      _contactoEnLinea = false;
      _estadoConexion = 'Reconectando...';
    });
    _reconnectTimer?.cancel();
    _reconnectTimer = Timer(const Duration(seconds: 3), () {
      if (!_disposed && mounted) {
        _conectarWebSocket();
        _cargarHistorial(silencioso: true);
      }
    });
  }

  void _scrollAlFinal() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _cargarHistorial({bool silencioso = false}) async {
    if (!silencioso) {
      setState(() {
        _cargandoHistorial = true;
        _errorMensaje = null;
      });
    }
    try {
      final lista = await widget.apiService.obtenerHistorial(
        widget.conversacion.conversacionId,
      );
      if (!mounted) return;
      final cantidadPrevia = _mensajes.length;
      setState(() {
        _mensajes = lista;
      });
      if (lista.length > cantidadPrevia || !silencioso) {
        _scrollAlFinal();
      }
    } on ApiException catch (exc) {
      if (!mounted || silencioso) return;
      setState(() {
        _errorMensaje = exc.message;
      });
    } finally {
      if (mounted && !silencioso) {
        setState(() {
          _cargandoHistorial = false;
        });
      }
    }
  }

  Future<void> _abrirCamaraSenas() async {
    final enviado = await Navigator.of(context).push<bool>(
      MaterialPageRoute<bool>(
        builder: (_) => CamaraLsbScreen(
          conversacionId: widget.conversacion.conversacionId,
          remitenteId: widget.sesion.usuarioId,
          apiService: widget.apiService,
        ),
      ),
    );
    if (enviado == true) {
      await _cargarHistorial(silencioso: true);
    }
  }

  Future<void> _enviarMensajeTexto() async {
    final texto = _textoController.text.trim();
    if (texto.isEmpty || texto.length > _maxCaracteres) {
      return;
    }

    setState(() {
      _enviandoTexto = true;
      _errorMensaje = null;
    });

    try {
      final enviado = await widget.apiService.enviarMensajeTexto(
        conversacionId: widget.conversacion.conversacionId,
        remitenteId: widget.sesion.usuarioId,
        texto: texto,
        generarVideoLsb: true,
      );
      _textoController.clear();
      if (!mounted) return;
      if (!_mensajes.any((m) => m.id == enviado.id)) {
        setState(() {
          _mensajes = [..._mensajes, enviado];
        });
        _scrollAlFinal();
      }
    } on ApiException catch (exc) {
      if (!mounted) return;
      setState(() {
        _errorMensaje = exc.message;
      });
    } finally {
      if (mounted) {
        setState(() {
          _enviandoTexto = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final textoActual = _textoController.text.trim();
    final puedeEnviar = textoActual.isNotEmpty && !_enviandoTexto;

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(widget.conversacion.contactoNombre),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (widget.enableWebSocket) ...[
                  Icon(
                    Icons.circle,
                    size: 10,
                    color: _contactoEnLinea
                        ? const Color(0xFF4ADE80)
                        : Colors.white70,
                  ),
                  const SizedBox(width: 6),
                ],
                Flexible(
                  child: Text(
                    widget.enableWebSocket
                        ? '$_estadoConexion · ${widget.conversacion.contactoCorreo}'
                        : widget.conversacion.contactoCorreo,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w500,
                      color: Colors.white70,
                    ),
                  ),
                ),
              ],
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Actualizar mensajes',
            onPressed: _cargandoHistorial ? null : () => _cargarHistorial(),
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            if (_errorMensaje != null)
              Container(
                width: double.infinity,
                color: WcagTheme.errorAltoContraste,
                padding:
                    const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                child: Text(
                  _errorMensaje!,
                  style: const TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            Expanded(
              child: _cargandoHistorial && _mensajes.isEmpty
                  ? const Center(child: CircularProgressIndicator())
                  : _mensajes.isEmpty
                      ? SingleChildScrollView(
                          physics: const AlwaysScrollableScrollPhysics(),
                          keyboardDismissBehavior:
                              ScrollViewKeyboardDismissBehavior.onDrag,
                          child: _GuiaVaciaWidget(
                            contactoNombre:
                                widget.conversacion.contactoNombre,
                          ),
                        )
                      : ListView.builder(
                          controller: _scrollController,
                          physics: const AlwaysScrollableScrollPhysics(),
                          keyboardDismissBehavior:
                              ScrollViewKeyboardDismissBehavior.onDrag,
                          padding: const EdgeInsets.all(14),
                          itemCount: _mensajes.length,
                          itemBuilder: (context, index) {
                            final msg = _mensajes[index];
                            return MensajeBurbujaWidget(
                              mensaje: msg,
                              esMio: msg.esMio(widget.sesion.usuarioId),
                              onVerVideo: msg.urlVideo == null
                                  ? null
                                  : () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute<void>(
                                          builder: (_) =>
                                              ReproductorVideoScreen(
                                            urlVideo: msg.urlVideo!,
                                            textoOriginal: msg.contenidoTexto,
                                            glosas: msg.glosas,
                                          ),
                                        ),
                                      );
                                    },
                            );
                          },
                        ),
            ),
            Container(
              padding: const EdgeInsets.fromLTRB(12, 10, 12, 12),
              decoration: const BoxDecoration(
                color: WcagTheme.superficie,
                border: Border(
                  top: BorderSide(color: WcagTheme.bordeNeutro, width: 1.5),
                ),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  GrabarSenasButtonWidget(onPressed: _abrirCamaraSenas),
                  const SizedBox(height: 8),
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.center,
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _textoController,
                          maxLength: _maxCaracteres,
                          maxLines: 2,
                          minLines: 1,
                          decoration: const InputDecoration(
                            labelText: 'Escribe un mensaje',
                            hintText: 'Ej.: Hola, ¿cómo estás?',
                            counterText: '',
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      ElevatedButton(
                        onPressed: puedeEnviar ? _enviarMensajeTexto : null,
                        style: ElevatedButton.styleFrom(
                          minimumSize: const Size(88, 52),
                        ),
                        child: _enviandoTexto
                            ? const SizedBox(
                                height: 20,
                                width: 20,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2.5,
                                  color: Colors.white,
                                ),
                              )
                            : const Text('Enviar'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _GuiaVaciaWidget extends StatelessWidget {
  final String contactoNombre;

  const _GuiaVaciaWidget({required this.contactoNombre});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(
              Icons.forum_outlined,
              size: 64,
              color: WcagTheme.primario,
            ),
            const SizedBox(height: 16),
            Text(
              'Inicia tu chat con $contactoNombre',
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 10),
            const Text(
              'Graba un video en lengua de señas o escribe un mensaje abajo '
              'para enviarlo.',
              textAlign: TextAlign.center,
              style: TextStyle(
                color: WcagTheme.textoOscuro,
                fontSize: 15,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
