"""Esquemas para conversaciones 1 a 1 entre contactos."""

from pydantic import BaseModel, EmailStr, Field, field_validator


class ConversacionCrearRequest(BaseModel):
    """Petición para iniciar o abrir una conversación por correo del contacto."""

    usuario_id: int = Field(..., gt=0)
    correo_contacto: EmailStr

    @field_validator("correo_contacto", mode="before")
    @classmethod
    def normalizar_correo(cls, value: object) -> object:
        """Normaliza el correo del contacto antes de validar."""
        if isinstance(value, str):
            return value.strip().lower()
        return value


class ConversacionResumenResponse(BaseModel):
    """Resumen de conversación mostrado en la lista principal de chats."""

    conversacion_id: int
    contacto_id: int
    contacto_nombre: str
    contacto_correo: str
    ultimo_mensaje: str | None = None
    fecha_ultimo_mensaje: str | None = None
    estado: str = "ACTIVA"
