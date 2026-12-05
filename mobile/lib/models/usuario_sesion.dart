/// Sesión activa del usuario obtenida mediante correo y nombre (sin teléfono).
class UsuarioSesion {
  final int usuarioId;
  final String correo;
  final String nombre;
  final bool nuevoUsuario;

  const UsuarioSesion({
    required this.usuarioId,
    required this.correo,
    required this.nombre,
    required this.nuevoUsuario,
  });

  factory UsuarioSesion.fromJson(Map<String, dynamic> json) {
    return UsuarioSesion(
      usuarioId: json['usuario_id'] as int,
      correo: json['correo'] as String,
      nombre: json['nombre'] as String,
      nuevoUsuario: (json['nuevo_usuario'] as bool?) ?? false,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'usuario_id': usuarioId,
      'correo': correo,
      'nombre': nombre,
      'nuevo_usuario': nuevoUsuario,
    };
  }
}
