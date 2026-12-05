import 'package:flutter/material.dart';

import '../core/theme/wcag_theme.dart';
import '../models/mensaje.dart';

/// Burbuja tipo chat (estilo WhatsApp accesible) para mensajes propios y recibidos.
class MensajeBurbujaWidget extends StatelessWidget {
  final Mensaje mensaje;
  final bool esMio;
  final VoidCallback? onVerVideo;

  const MensajeBurbujaWidget({
    super.key,
    required this.mensaje,
    required this.esMio,
    this.onVerVideo,
  });

  @override
  Widget build(BuildContext context) {
    final bordeColor =
        esMio ? WcagTheme.primario : WcagTheme.secundarioCamara;
    final fondoBurbuja =
        esMio ? const Color(0xFFEFF6FF) : WcagTheme.superficie;
    final tieneVideo = mensaje.urlVideo != null && mensaje.urlVideo!.isNotEmpty;

    return Align(
      alignment: esMio ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: const BoxConstraints(maxWidth: 420),
        margin: const EdgeInsets.symmetric(vertical: 6),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: fondoBurbuja,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: bordeColor, width: 2),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(
                  tieneVideo ? Icons.videocam : Icons.chat_bubble_outline,
                  color: bordeColor,
                  size: 19,
                ),
                const SizedBox(width: 8),
                Flexible(
                  child: Text(
                    esMio ? 'Tú' : mensaje.remitenteNombre,
                    style: TextStyle(
                      color: bordeColor,
                      fontWeight: FontWeight.w800,
                      fontSize: 13,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Text(
              mensaje.contenidoTexto,
              style: TextStyle(
                color: WcagTheme.textoOscuro,
                fontSize: mensaje.esSenaATexto ? 21 : 17,
                fontWeight:
                    mensaje.esSenaATexto ? FontWeight.w800 : FontWeight.w600,
              ),
            ),
            if (mensaje.confianzaIa != null) ...[
              const SizedBox(height: 8),
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: WcagTheme.secundarioCamara,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  'Confianza IA: ${(mensaje.confianzaIa! * 100).round()}%',
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            ],
            if (tieneVideo) ...[
              const SizedBox(height: 12),
              ElevatedButton.icon(
                onPressed: onVerVideo,
                icon: const Icon(Icons.play_arrow, size: 22),
                label: Text(
                  mensaje.esVideoSena ? 'Ver Video (Seña)' : 'Ver Video LSB',
                ),
                style: ElevatedButton.styleFrom(
                  backgroundColor: bordeColor,
                  foregroundColor: Colors.white,
                  minimumSize: const Size(WcagTheme.minTouchTarget, 48),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
