"""Esquemas Pydantic para información del modelo IA y traducción de video LSB."""

from pydantic import BaseModel


class SignoDetectadoResponse(BaseModel):
    """Signo individual reconocido por una ventana de 30 fotogramas."""

    texto: str
    confianza: float


class IaInfoResponse(BaseModel):
    """Metadatos del modelo ONNX de Lengua de Señas Boliviana (LSB)."""

    modelo_cargado: bool
    nombre_modelo: str
    total_clases: int
    ventana_frames: int
    features_por_frame: int
    umbral_confianza: float
    clases: list[str]
    atribucion: str


class TraduccionVideoIaResponse(BaseModel):
    """Respuesta de diagnóstico y traducción de un video en LSB."""

    texto: str | None
    confianza: float
    signos_detectados: list[SignoDetectadoResponse]
    manos_detectadas: bool
    frames_totales: int
    frames_con_manos: int
    tiempo_inferencia_ms: int
    modelo: str
    mensaje_estado: str
