/// Respuesta del endpoint de traducción de señas a texto (CU-02).
class TraduccionTextoResult {
  final int mensajeId;
  final String texto;
  final double confianza;

  const TraduccionTextoResult({
    required this.mensajeId,
    required this.texto,
    required this.confianza,
  });

  factory TraduccionTextoResult.fromJson(Map<String, dynamic> json) {
    return TraduccionTextoResult(
      mensajeId: json['mensaje_id'] as int,
      texto: json['texto'] as String,
      confianza: (json['confianza'] as num).toDouble(),
    );
  }
}

/// Respuesta del endpoint de conversión de texto a video LSB (CU-03).
class TraduccionVideoResult {
  final int mensajeId;
  final String texto;
  final List<String> glosas;
  final String urlVideo;
  final int tiempoGeneracionMs;

  const TraduccionVideoResult({
    required this.mensajeId,
    required this.texto,
    required this.glosas,
    required this.urlVideo,
    required this.tiempoGeneracionMs,
  });

  factory TraduccionVideoResult.fromJson(Map<String, dynamic> json) {
    final rawGlosas = json['glosas'] as List<dynamic>;
    return TraduccionVideoResult(
      mensajeId: json['mensaje_id'] as int,
      texto: json['texto'] as String,
      glosas: rawGlosas.map((item) => item.toString()).toList(),
      urlVideo: json['url_video'] as String,
      tiempoGeneracionMs: json['tiempo_generacion_ms'] as int,
    );
  }
}
