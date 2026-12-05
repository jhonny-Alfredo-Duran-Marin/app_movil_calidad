"""Esquemas de solicitud y respuesta para usuarios (correo + nombre)."""

from pydantic import BaseModel, EmailStr, field_validator


class UsuarioAccesoRequest(BaseModel):
    """Registro o inicio de sesión simplificado sin número telefónico ni contraseña."""

    correo: EmailStr
    nombre: str

    @field_validator("correo", mode="before")
    @classmethod
    def normalizar_correo(cls, value: object) -> object:
        """Elimina espacios y normaliza a minúsculas antes de validar."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("nombre")
    @classmethod
    def validar_nombre(cls, value: str) -> str:
        """Valida que el nombre visible no esté vacío ni supere 100 caracteres."""
        limpio = value.strip()
        if not limpio:
            raise ValueError("El nombre no puede estar vacío.")
        if len(limpio) > 100:
            raise ValueError("El nombre no puede superar los 100 caracteres.")
        return limpio


class UsuarioResponse(BaseModel):
    """Respuesta de sesión activa del usuario autenticado."""

    usuario_id: int
    correo: str
    nombre: str
    nuevo_usuario: bool


class UsuarioPublicoResponse(BaseModel):
    """Información pública de contacto para iniciar conversaciones."""

    usuario_id: int
    correo: str
    nombre: str
