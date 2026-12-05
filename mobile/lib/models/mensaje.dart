/// Mensaje cronológico dentro de una conversación 1 a 1.
class Mensaje {
  final int id;
  final int conversacionId;
  final int remitenteId;
  final String remitenteNombre;
  final String tipoOrigen;
  final String contenidoTexto;
  final String? urlVideo;
  final List<String> glosas;
  final double? confianzaIa;
  final String fechaHora;

  const Mensaje({
    required this.id,
    required this.conversacionId,
    required this.remitenteId,
    required this.remitenteNombre,
    required this.tipoOrigen,
    required this.contenidoTexto,
    this.urlVideo,
    this.glosas = const [],
    this.confianzaIa,
    required this.fechaHora,
  });

  bool esMio(int miUsuarioId) => remitenteId == miUsuarioId;

  bool get esVideoSena => tipoOrigen == 'VIDEO_SENA';

  bool get esSenaATexto => tipoOrigen == 'SENA_A_TEXTO';

  factory Mensaje.fromJson(Map<String, dynamic> json) {
    final rawGlosas = json['glosas'];
    final parsedGlosas = rawGlosas is List
        ? rawGlosas.map((item) => item.toString()).toList()
        : const <String>[];
    return Mensaje(
      id: json['id'] as int,
      conversacionId: json['conversacion_id'] as int,
      remitenteId: json['remitente_id'] as int,
      remitenteNombre: (json['remitente_nombre'] as String?) ?? 'Usuario',
      tipoOrigen: json['tipo_origen'] as String,
      contenidoTexto: json['contenido_texto'] as String,
      urlVideo: json['url_video'] as String?,
      glosas: parsedGlosas,
      confianzaIa: (json['confianza_ia'] as num?)?.toDouble(),
      fechaHora: json['fecha_hora'] as String,
    );
  }
}
