/// Contacto encontrado al buscar por correo electrónico.
class UsuarioContacto {
  final int usuarioId;
  final String correo;
  final String nombre;

  const UsuarioContacto({
    required this.usuarioId,
    required this.correo,
    required this.nombre,
  });

  factory UsuarioContacto.fromJson(Map<String, dynamic> json) {
    return UsuarioContacto(
      usuarioId: json['usuario_id'] as int,
      correo: json['correo'] as String,
      nombre: json['nombre'] as String,
    );
  }
}
