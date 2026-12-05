import 'dart:math' as math;

import 'package:flutter/material.dart';

/// Paleta, tipografía y utilidades de contraste conforme a WCAG 2.2.
class WcagTheme {
  static const Color fondoClaro = Color(0xFFF8FAFC);
  static const Color superficie = Color(0xFFFFFFFF);
  static const Color textoOscuro = Color(0xFF0F172A);
  static const Color primario = Color(0xFF0F3D7A);
  static const Color secundarioCamara = Color(0xFF065F46);
  static const Color errorAltoContraste = Color(0xFF991B1B);
  static const Color guiaManosVerde = Color(0xFF15803D);
  static const Color bordeNeutro = Color(0xFF475569);

  /// Tamaño mínimo táctil recomendado por WCAG 2.2 y Material Accessibility.
  static const double minTouchTarget = 48.0;

  static double _linealizarCanal(double canal) {
    return canal <= 0.03928
        ? canal / 12.92
        : math.pow((canal + 0.055) / 1.055, 2.4).toDouble();
  }

  /// Calcula la luminancia relativa de un color según W3C WCAG 2.2.
  static double luminanciaRelativa(Color color) {
    final r = _linealizarCanal(color.r);
    final g = _linealizarCanal(color.g);
    final b = _linealizarCanal(color.b);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }

  /// Calcula la relación de contraste entre primer plano y fondo (1.0 a 21.0).
  static double calcularRelacionContraste(Color foreground, Color background) {
    final lumA = luminanciaRelativa(foreground);
    final lumB = luminanciaRelativa(background);
    final clara = math.max(lumA, lumB);
    final oscura = math.min(lumA, lumB);
    return (clara + 0.05) / (oscura + 0.05);
  }

  /// Tema Material 3 accesible con alto contraste y controles táctiles amplios.
  static ThemeData buildTheme() {
    const colorScheme = ColorScheme.light(
      primary: primario,
      onPrimary: Colors.white,
      secondary: secundarioCamara,
      onSecondary: Colors.white,
      error: errorAltoContraste,
      onError: Colors.white,
      surface: superficie,
      onSurface: textoOscuro,
    );

    return ThemeData(
      useMaterial3: true,
      colorScheme: colorScheme,
      scaffoldBackgroundColor: fondoClaro,
      appBarTheme: const AppBarTheme(
        backgroundColor: primario,
        foregroundColor: Colors.white,
        elevation: 0,
        titleTextStyle: TextStyle(
          color: Colors.white,
          fontSize: 20,
          fontWeight: FontWeight.w700,
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: primario,
          foregroundColor: Colors.white,
          minimumSize: const Size(minTouchTarget, 52),
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
          textStyle: const TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.w700,
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: primario,
          minimumSize: const Size(minTouchTarget, 48),
          side: const BorderSide(color: primario, width: 2),
          textStyle: const TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.w700,
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: superficie,
        labelStyle: const TextStyle(
          color: textoOscuro,
          fontWeight: FontWeight.w600,
          fontSize: 16,
        ),
        hintStyle: const TextStyle(color: bordeNeutro, fontSize: 15),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: bordeNeutro, width: 1.5),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: bordeNeutro, width: 1.5),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: primario, width: 2.5),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: errorAltoContraste, width: 2),
        ),
      ),
      textTheme: const TextTheme(
        headlineMedium: TextStyle(
          color: textoOscuro,
          fontSize: 26,
          fontWeight: FontWeight.w800,
        ),
        titleMedium: TextStyle(
          color: textoOscuro,
          fontSize: 18,
          fontWeight: FontWeight.w700,
        ),
        bodyLarge: TextStyle(
          color: textoOscuro,
          fontSize: 16,
          height: 1.4,
        ),
        bodyMedium: TextStyle(
          color: textoOscuro,
          fontSize: 15,
          height: 1.4,
        ),
      ),
    );
  }
}
