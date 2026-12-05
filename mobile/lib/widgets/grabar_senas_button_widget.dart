import 'package:flutter/material.dart';

import '../core/theme/wcag_theme.dart';

/// Botón principal accesible (WCAG 2.2) para grabar y enviar un video en señas.
class GrabarSenasButtonWidget extends StatelessWidget {
  final VoidCallback? onPressed;

  const GrabarSenasButtonWidget({
    super.key,
    required this.onPressed,
  });

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label:
          'Grabar señas en Lengua de Señas Boliviana para traducir a texto',
      child: SizedBox(
        width: double.infinity,
        child: ElevatedButton.icon(
          onPressed: onPressed,
          icon: const Icon(Icons.videocam, size: 28),
          label: const Text('Grabar Video (Señas)'),
          style: ElevatedButton.styleFrom(
            backgroundColor: WcagTheme.secundarioCamara,
            foregroundColor: Colors.white,
            minimumSize: const Size(double.infinity, 56),
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
            textStyle: const TextStyle(
              fontSize: 17,
              fontWeight: FontWeight.w800,
            ),
          ),
        ),
      ),
    );
  }
}
