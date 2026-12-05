/// Extractor y formateador de 21 puntos clave (x, y, z) de mano para MediaPipe.
///
/// Provee la interfaz de captura de secuencia lista para conectarse al plugin
/// nativo de MediaPipe Hands en Android, incluyendo generación de muestra válida
/// para pruebas integrales cuando la cámara no cuenta con el SDK nativo en vivo.
class LandmarksExtractor {
  const LandmarksExtractor();

  /// Genera una secuencia estructurada de fotogramas con 21 landmarks (x, y, z).
  List<List<List<double>>> capturarSecuenciaMuestra({int frames = 5}) {
    final frameBase = List<List<double>>.generate(21, (i) {
      final x = ((i % 5) * 0.12).clamp(0.0, 1.0).toDouble();
      final y = ((i ~/ 5) * 0.14).clamp(0.0, 1.0).toDouble();
      final z = ((i % 3) * 0.02).toDouble();
      return [x, y, z];
    });
    return List<List<List<double>>>.generate(frames, (_) => frameBase);
  }
}
