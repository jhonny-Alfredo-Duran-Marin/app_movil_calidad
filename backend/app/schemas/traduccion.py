"""Esquemas de solicitud y respuesta para traducción señas↔texto y texto↔video."""

from pydantic import BaseModel, Field, field_validator

from app.config import get_settings


class LandmarksRequest(BaseModel):
    """Secuencia temporal de landmarks extraídos por MediaPipe Hands (CU-02)."""

    conversacion_id: int = Field(..., gt=0)
    landmarks: list[list[list[float]]]
    remitente_id: int | None = Field(default=None, gt=0)


class TraduccionTextoResponse(BaseModel):
    """Resultado de la inferencia de señas a texto en español."""

    mensaje_id: int
    texto: str
    confianza: float


class TextoRequest(BaseModel):
    """Respuesta escrita en español para convertir a clip de video LSB (CU-03)."""

    conversacion_id: int = Field(..., gt=0)
    texto: str
    remitente_id: int | None = Field(default=None, gt=0)

    @field_validator("texto")
    @classmethod
    def validar_longitud_texto(cls, value: str) -> str:
        """Valida que el texto no esté vacío ni exceda el límite configurado (RN04)."""
        limpio = value.strip()
        if not limpio:
            raise ValueError("El texto no puede estar vacío.")
        max_len = get_settings().max_text_length
        if len(limpio) > max_len:
            raise ValueError(
                f"El texto supera el límite máximo permitido de {max_len} caracteres."
            )
        return limpio


class TraduccionVideoResponse(BaseModel):
    """Resultado del ensamblaje de clips LSB mediante FFmpeg."""

    mensaje_id: int
    texto: str
    glosas: list[str]
    url_video: str
    tiempo_generacion_ms: int
