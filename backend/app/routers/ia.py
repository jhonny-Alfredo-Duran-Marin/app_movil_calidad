"""Router de inteligencia artificial LSB (MediaPipe Holistic + ONNX)."""

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.ai.clases_lsb import SIGNOS_LSB
from app.ai.traductor_onnx import TraductorOnnxLSB, get_traductor_onnx
from app.config import Settings, get_settings
from app.schemas.ia import (
    IaInfoResponse,
    SignoDetectadoResponse,
    TraduccionVideoIaResponse,
)
from app.services.video_ffmpeg_service import VideoFFmpegService

router = APIRouter(prefix="/api/v1/ia", tags=["Inteligencia Artificial LSB"])


@router.get("/info", response_model=IaInfoResponse)
def obtener_info_ia(settings: Settings = Depends(get_settings)) -> IaInfoResponse:
    """Devuelve estado del modelo ONNX LSB, sus 58 clases y atribución MIT."""
    modelo_cargado = settings.model_path.is_file()
    if modelo_cargado:
        get_traductor_onnx(str(settings.model_path))

    clases = [
        signo for idx, signo in sorted(SIGNOS_LSB.items()) if signo.strip()
    ]
    return IaInfoResponse(
        modelo_cargado=modelo_cargado,
        nombre_modelo=settings.model_path.name,
        total_clases=len(SIGNOS_LSB),
        ventana_frames=TraductorOnnxLSB.VENTANA_FRAMES,
        features_por_frame=TraductorOnnxLSB.FEATURES_POR_FRAME,
        umbral_confianza=settings.ai_video_confidence_threshold,
        clases=clases,
        atribucion=(
            "Modelo Transformer Encoder ONNX y extracción geométrica basados en "
            "freddxvill/Proyecto_Traductor_de_la_LSB (Licencia MIT, Freddy Villca Villegas)."
        ),
    )


@router.post("/traducir-video", response_model=TraduccionVideoIaResponse)
async def traducir_video_lsb(
    video: UploadFile = File(...),
    umbral: float | None = Form(default=None),
    settings: Settings = Depends(get_settings),
) -> TraduccionVideoIaResponse:
    """Analiza un video en LSB con MediaPipe Holistic + ONNX y devuelve la traducción."""
    if not settings.model_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El modelo ONNX de LSB no está disponible en el servidor.",
        )

    umbral_efectivo = (
        umbral
        if umbral is not None and 0.0 <= umbral <= 1.0
        else settings.ai_video_confidence_threshold
    )

    contenido_bytes = await video.read()
    ext = Path(video.filename or "").suffix.lower()
    if not ext and video.content_type:
        if "webm" in video.content_type:
            ext = ".webm"
        elif "quicktime" in video.content_type:
            ext = ".mov"
        else:
            ext = ".mp4"

    ffmpeg_service = VideoFFmpegService()
    try:
        nombre_archivo = ffmpeg_service.guardar_y_normalizar_video(
            contenido_bytes=contenido_bytes,
            extension_original=ext or ".mp4",
            output_dir=settings.output_dir,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    temp_video_path = settings.output_dir / nombre_archivo
    try:
        traductor = get_traductor_onnx(str(settings.model_path))
        resultado = traductor.traducir_video(temp_video_path, umbral=umbral_efectivo)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    finally:
        temp_video_path.unlink(missing_ok=True)

    if resultado.texto:
        estado = "Traducción completada."
    elif not resultado.manos_detectadas:
        estado = "No se detectaron manos en el video. Intenta con mejor iluminación."
    else:
        estado = (
            "Se detectaron manos, pero la seña no superó el umbral de confianza "
            f"({umbral_efectivo:.2f})."
        )

    return TraduccionVideoIaResponse(
        texto=resultado.texto,
        confianza=resultado.confianza,
        signos_detectados=[
            SignoDetectadoResponse(texto=s.texto, confianza=s.confianza)
            for s in resultado.signos_detectados
        ],
        manos_detectadas=resultado.manos_detectadas,
        frames_totales=resultado.frames_totales,
        frames_con_manos=resultado.frames_con_manos,
        tiempo_inferencia_ms=resultado.tiempo_inferencia_ms,
        modelo=resultado.modelo,
        mensaje_estado=estado,
    )
