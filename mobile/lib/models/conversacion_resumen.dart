/// Resumen de una conversación 1 a 1 mostrado en la bandeja de chats.
class ConversacionResumen {
  final int conversacionId;
  final int contactoId;
  final String contactoNombre;
  final String contactoCorreo;
  final String? ultimoMensaje;
  final String? fechaUltimoMensaje;
  final String estado;

  const ConversacionResumen({
    required this.conversacionId,
    required this.contactoId,
    required this.contactoNombre,
    required this.contactoCorreo,
    this.ultimoMensaje,
    this.fechaUltimoMensaje,
    this.estado = 'ACTIVA',
  });

  factory ConversacionResumen.fromJson(Map<String, dynamic> json) {
    return ConversacionResumen(
      conversacionId: json['conversacion_id'] as int,
      contactoId: json['contacto_id'] as int,
      contactoNombre: json['contacto_nombre'] as String,
      contactoCorreo: json['contacto_correo'] as String,
      ultimoMensaje: json['ultimo_mensaje'] as String?,
      fechaUltimoMensaje: json['fecha_ultimo_mensaje'] as String?,
      estado: (json['estado'] as String?) ?? 'ACTIVA',
    );
  }
}
