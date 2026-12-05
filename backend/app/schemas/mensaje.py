"""Esquemas para mensajería de texto, video de señas e historial."""

from pydantic import BaseModel, Field, field_validator

from app.config import get_settings


class MensajeTextoRequest(BaseModel):
    """Envío de mensaje de texto dentro de una conversación 1 a 1."""

    conversacion_id: int = Field(..., gt=0)
    remitente_id: int = Field(..., gt=0)
    texto: str
    generar_video_lsb: bool = True

    @field_validator("texto")
    @classmethod
    def validar_texto(cls, value: str) -> str:
        """Valida texto no vacío y dentro del límite RN04."""
        limpio = value.strip()
        if not limpio:
            raise ValueError("El mensaje no puede estar vacío.")
        max_len = get_settings().max_text_length
        if len(limpio) > max_len:
            raise ValueError(
                f"El mensaje supera el límite máximo permitido de {max_len} caracteres."
            )
        return limpio


class MensajeResponse(BaseModel):
    """Representación de un mensaje intercambiado en una conversación."""

    id: int
    conversacion_id: int
    remitente_id: int
    remitente_nombre: str
    tipo_origen: str
    contenido_texto: str
    url_video: str | None = None
    glosas: list[str] = Field(default_factory=list)
    confianza_ia: float | None = None
    fecha_hora: str
