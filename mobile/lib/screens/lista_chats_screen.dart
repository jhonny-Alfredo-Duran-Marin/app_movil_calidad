import 'dart:async';

import 'package:flutter/material.dart';

import '../core/theme/wcag_theme.dart';
import '../models/contacto.dart';
import '../models/conversacion_resumen.dart';
import '../models/usuario_sesion.dart';
import '../services/api_service.dart';
import '../services/session_storage.dart';
import 'acceso_correo_screen.dart';
import 'conversacion_screen.dart';

/// Pantalla de contactos y bandeja de chats 1 a 1 (búsqueda por correo o nombre).
class ListaChatsScreen extends StatefulWidget {
  final UsuarioSesion sesion;
  final ApiService apiService;
  final SessionStorage? sessionStorage;
  final bool autoLoadChats;
  final bool enablePolling;

  const ListaChatsScreen({
    super.key,
    required this.sesion,
    required this.apiService,
    this.sessionStorage,
    this.autoLoadChats = true,
    this.enablePolling = true,
  });

  @override
  State<ListaChatsScreen> createState() => _ListaChatsScreenState();
}

class _ListaChatsScreenState extends State<ListaChatsScreen> {
  final TextEditingController _busquedaController = TextEditingController();
  List<ConversacionResumen> _chats = const [];
  List<UsuarioContacto> _contactosDisponibles = const [];
  List<UsuarioContacto> _resultadosBusqueda = const [];
  bool _cargandoChats = false;
  bool _buscando = false;
  bool _yaBusco = false;
  String? _errorMensaje;
  Timer? _pollingTimer;

  @override
  void initState() {
    super.initState();
    if (widget.autoLoadChats) {
      _cargarChats();
    }
    if (widget.enablePolling) {
      _pollingTimer = Timer.periodic(
        const Duration(seconds: 4),
        (_) => _cargarChats(silencioso: true),
      );
    }
  }

  @override
  void dispose() {
    _pollingTimer?.cancel();
    _busquedaController.dispose();
    super.dispose();
  }

  Future<void> _cargarChats({bool silencioso = false}) async {
    if (!silencioso) {
      setState(() {
        _cargandoChats = true;
        _errorMensaje = null;
      });
    }
    try {
      final chats = await widget.apiService.listarConversaciones(
        widget.sesion.usuarioId,
      );
      final contactos = await widget.apiService.buscarUsuariosPorCorreo(
        '',
        excluirUsuarioId: widget.sesion.usuarioId,
      );
      if (!mounted) return;
      setState(() {
        _chats = chats;
        _contactosDisponibles = contactos;
      });
    } on ApiException catch (exc) {
      if (!mounted || silencioso) return;
      setState(() {
        _errorMensaje = exc.message;
      });
    } finally {
      if (mounted && !silencioso) {
        setState(() {
          _cargandoChats = false;
        });
      }
    }
  }

  Future<void> _buscarPorCorreo() async {
    final query = _busquedaController.text.trim();
    if (query.isEmpty) {
      setState(() {
        _resultadosBusqueda = const [];
        _yaBusco = false;
      });
      await _cargarChats();
      return;
    }

    setState(() {
      _buscando = true;
      _errorMensaje = null;
    });

    try {
      final encontrados = await widget.apiService.buscarUsuariosPorCorreo(
        query,
        excluirUsuarioId: widget.sesion.usuarioId,
      );
      if (!mounted) return;
      setState(() {
        _resultadosBusqueda = encontrados;
        _yaBusco = true;
      });
    } on ApiException catch (exc) {
      if (!mounted) return;
      setState(() {
        _errorMensaje = exc.message;
      });
    } finally {
      if (mounted) {
        setState(() {
          _buscando = false;
        });
      }
    }
  }

  Future<void> _abrirChatConCorreo(String correoContacto) async {
    setState(() {
      _errorMensaje = null;
    });
    try {
      final resumen = await widget.apiService.crearOAbrirConversacion(
        usuarioId: widget.sesion.usuarioId,
        correoContacto: correoContacto,
      );
      if (!mounted) return;
      await _abrirConversacion(resumen);
    } on ApiException catch (exc) {
      if (!mounted) return;
      setState(() {
        _errorMensaje = exc.message;
      });
    }
  }

  Future<void> _abrirConversacion(ConversacionResumen resumen) async {
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => ConversacionScreen(
          sesion: widget.sesion,
          conversacion: resumen,
          apiService: widget.apiService,
          enableWebSocket: widget.enablePolling,
        ),
      ),
    );
    await _cargarChats();
  }

  Future<void> _cerrarSesion() async {
    if (widget.sessionStorage != null) {
      await widget.sessionStorage!.limpiarSesion();
    }
    if (!mounted) return;
    await Navigator.of(context).pushReplacement(
      MaterialPageRoute<void>(
        builder: (_) => AccesoCorreoScreen(
          apiService: widget.apiService,
          sessionStorage: widget.sessionStorage,
        ),
      ),
    );
  }

  Widget _construirTarjetaContacto(UsuarioContacto contacto) {
    return Card(
      margin: const EdgeInsets.symmetric(vertical: 4),
      child: ListTile(
        leading: const CircleAvatar(
          backgroundColor: WcagTheme.secundarioCamara,
          foregroundColor: Colors.white,
          child: Icon(Icons.person),
        ),
        title: Text(
          contacto.nombre,
          style: const TextStyle(fontWeight: FontWeight.w700),
        ),
        subtitle: Text(contacto.correo),
        trailing: ElevatedButton(
          onPressed: () => _abrirChatConCorreo(contacto.correo),
          style: ElevatedButton.styleFrom(
            backgroundColor: WcagTheme.secundarioCamara,
            minimumSize: const Size(88, 48),
          ),
          child: const Text('Chatear'),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Chats LSB'),
        actions: [
          IconButton(
            tooltip: 'Actualizar conversaciones',
            onPressed: _cargandoChats ? null : () => _cargarChats(),
            icon: const Icon(Icons.refresh),
          ),
          IconButton(
            tooltip: 'Cerrar sesión',
            onPressed: _cerrarSesion,
            icon: const Icon(Icons.logout),
          ),
        ],
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () => _cargarChats(),
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
            padding: const EdgeInsets.all(16),
            children: [
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: WcagTheme.superficie,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: WcagTheme.primario, width: 1.5),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Hola, ${widget.sesion.nombre}',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    Text(
                      widget.sesion.correo,
                      style: const TextStyle(
                        color: WcagTheme.bordeNeutro,
                        fontSize: 14,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      key: const Key('campo_buscar_correo'),
                      controller: _busquedaController,
                      keyboardType: TextInputType.emailAddress,
                      textInputAction: TextInputAction.search,
                      onSubmitted: (_) => _buscarPorCorreo(),
                      decoration: const InputDecoration(
                        labelText: 'Buscar por correo o nombre',
                        hintText: 'ej.: jhonny o correo@gmail.com',
                        prefixIcon: Icon(Icons.search),
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  ElevatedButton(
                    onPressed: _buscando ? null : _buscarPorCorreo,
                    child: _buscando
                        ? const SizedBox(
                            height: 20,
                            width: 20,
                            child: CircularProgressIndicator(
                              strokeWidth: 2.5,
                              color: Colors.white,
                            ),
                          )
                        : const Text('Buscar'),
                  ),
                ],
              ),
              if (_errorMensaje != null) ...[
                const SizedBox(height: 10),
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
              const SizedBox(height: 16),
              if (_cargandoChats &&
                  _chats.isEmpty &&
                  _contactosDisponibles.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 32),
                  child: Center(child: CircularProgressIndicator()),
                )
              else ...[
                if (_yaBusco) ...[
                  Text(
                    'Resultados de búsqueda',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 6),
                  if (_resultadosBusqueda.isEmpty)
                    const Padding(
                      padding: EdgeInsets.only(bottom: 12),
                      child: Text(
                        'No se encontraron usuarios con ese correo o nombre.',
                        style: TextStyle(color: WcagTheme.textoOscuro),
                      ),
                    )
                  else
                    ..._resultadosBusqueda.map(_construirTarjetaContacto),
                  const SizedBox(height: 12),
                ],
                Text(
                  'Mis conversaciones',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 8),
                if (_chats.isEmpty)
                  const Padding(
                    padding: EdgeInsets.only(bottom: 16),
                    child: Text(
                      'Todavía no tienes conversaciones activas.',
                      style: TextStyle(
                        color: WcagTheme.bordeNeutro,
                        fontSize: 15,
                      ),
                    ),
                  )
                else
                  ..._chats.map(
                    (chat) => Card(
                      margin: const EdgeInsets.symmetric(vertical: 5),
                      child: ListTile(
                        minVerticalPadding: 14,
                        leading: const CircleAvatar(
                          backgroundColor: WcagTheme.primario,
                          foregroundColor: Colors.white,
                          child: Icon(Icons.chat),
                        ),
                        title: Text(
                          chat.contactoNombre,
                          style: const TextStyle(
                            fontWeight: FontWeight.w800,
                            fontSize: 17,
                          ),
                        ),
                        subtitle: Text(
                          chat.ultimoMensaje ?? chat.contactoCorreo,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () => _abrirConversacion(chat),
                      ),
                    ),
                  ),
                const SizedBox(height: 16),
                Text(
                  'Personas registradas',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 8),
                if (_contactosDisponibles.isEmpty)
                  const Text(
                    'No hay otras personas registradas todavía.',
                    style: TextStyle(
                      color: WcagTheme.bordeNeutro,
                      fontSize: 15,
                    ),
                  )
                else
                  ..._contactosDisponibles.map(_construirTarjetaContacto),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
