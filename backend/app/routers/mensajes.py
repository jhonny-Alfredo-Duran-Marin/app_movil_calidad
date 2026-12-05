"""Router de envío de mensajes (texto / video de señas) e historial en tiempo real."""

import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.ai.traductor_onnx import get_traductor_onnx
from app.config import Settings, get_settings
from app.repositories.clip_repository import ClipRepository
from app.repositories.conversacion_repository import ConversacionRepository
from app.repositories.mensaje_repository import MensajeRepository
from app.schemas.mensaje import MensajeResponse, MensajeTextoRequest
from app.services.connection_manager_ws import ws_manager
from app.services.glosa_translator_service import GlosaTranslatorService
from app.services.video_ffmpeg_service import VideoFFmpegService

router = APIRouter(prefix="/api/v1/mensajes", tags=["Mensajes"])


@router.get("/{conversacion_id}", response_model=list[MensajeResponse])
def obtener_historial(
    conversacion_id: int,
    settings: Settings = Depends(get_settings),
) -> list[MensajeResponse]:
    """Retorna todos los mensajes de la conversación ordenados cronológicamente."""
    conv_repo = ConversacionRepository(settings.db_path)
    if conv_repo.obtener_conversacion(conversacion_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversación no encontrada.",
        )

    mensaje_repo = MensajeRepository(settings.db_path)
    mensajes = mensaje_repo.listar_por_conversacion(conversacion_id)
    return [MensajeResponse(**msg) for msg in mensajes]


def _procesar_y_guardar_mensaje_texto(
    payload: MensajeTextoRequest,
    settings: Settings,
) -> MensajeResponse:
    """Ejecuta validación de sala, ensamblaje FFmpeg y persistencia SQLite sin bloquear el event loop."""
    conv_repo = ConversacionRepository(settings.db_path)
    if conv_repo.obtener_conversacion(payload.conversacion_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversación no encontrada.",
        )
    if not conv_repo.usuario_pertenece(payload.conversacion_id, payload.remitente_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El usuario no pertenece a esta conversación.",
        )

    tipo_origen = "TEXTO"
    url_video: str | None = None
    glosas: list[str] = []

    if payload.generar_video_lsb:
        clip_repo = ClipRepository(settings.db_path)
        mapa_clips = clip_repo.obtener_mapa_clips()
        glosa_service = GlosaTranslatorService()
        try:
            glosas, rutas_clips = glosa_service.resolver_secuencia_clips(
                payload.texto,
                mapa_clips,
            )
            ffmpeg_service = VideoFFmpegService()
            nombre_archivo, _ = ffmpeg_service.concatenar(
                rutas_clips=rutas_clips,
                output_dir=settings.output_dir,
                clips_dir=settings.clips_dir,
            )
            url_video = f"/static/videos_generados/{nombre_archivo}"
            tipo_origen = "TEXTO_A_VIDEO"
        except (ValueError, FileNotFoundError, RuntimeError):
            tipo_origen = "TEXTO"
            url_video = None
            glosas = []

    mensaje_repo = MensajeRepository(settings.db_path)
    guardado = mensaje_repo.guardar_mensaje(
        conversacion_id=payload.conversacion_id,
        remitente_id=payload.remitente_id,
        tipo_origen=tipo_origen,
        contenido_texto=payload.texto,
        url_video=url_video,
        glosas=glosas,
    )
    return MensajeResponse(**guardado)


@router.post("/texto", response_model=MensajeResponse)
async def enviar_mensaje_texto(
    payload: MensajeTextoRequest,
    settings: Settings = Depends(get_settings),
) -> MensajeResponse:
    """Envía un mensaje de texto, genera su clip LSB y lo difunde por WebSocket."""
    respuesta = await asyncio.to_thread(
        _procesar_y_guardar_mensaje_texto,
        payload,
        settings,
    )
    await ws_manager.difundir_a_sala(
        payload.conversacion_id,
        {"evento": "nuevo_mensaje", "mensaje": respuesta.model_dump()},
    )
    return respuesta


@router.post("/video", response_model=MensajeResponse)
async def enviar_mensaje_video(
    conversacion_id: int = Form(..., gt=0),
    remitente_id: int = Form(..., gt=0),
    texto_opcional: str = Form(""),
    video: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> MensajeResponse:
    """Recibe un video en señas, ejecuta la IA LSB y lo difunde por WebSocket."""
    conv_repo = ConversacionRepository(settings.db_path)
    if conv_repo.obtener_conversacion(conversacion_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversación no encontrada.",
        )
    if not conv_repo.usuario_pertenece(conversacion_id, remitente_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El usuario no pertenece a esta conversación.",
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

    texto_limpio = texto_opcional.strip()
    if len(texto_limpio) > settings.max_text_length:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"La descripción supera el límite máximo de "
                f"{settings.max_text_length} caracteres."
            ),
        )

    confianza_ia: float | None = None
    if texto_limpio:
        contenido_texto = texto_limpio
    else:
        video_path = settings.output_dir / nombre_archivo
        try:
            traductor = get_traductor_onnx(str(settings.model_path))
            resultado = traductor.traducir_video(
                video_path,
                umbral=settings.ai_video_confidence_threshold,
            )
            if resultado.texto:
                contenido_texto = resultado.texto
                confianza_ia = resultado.confianza
            elif not resultado.manos_detectadas:
                contenido_texto = "Video en señas (no se detectaron manos con claridad)"
            else:
                contenido_texto = (
                    "Video en señas (seña no reconocida con suficiente confianza)"
                )
                confianza_ia = resultado.confianza
        except FileNotFoundError:
            contenido_texto = "Video en lengua de señas (modelo IA no disponible)"

    url_video = f"/static/videos_generados/{nombre_archivo}"

    mensaje_repo = MensajeRepository(settings.db_path)
    guardado = mensaje_repo.guardar_mensaje(
        conversacion_id=conversacion_id,
        remitente_id=remitente_id,
        tipo_origen="VIDEO_SENA",
        contenido_texto=contenido_texto,
        url_video=url_video,
        confianza_ia=confianza_ia,
    )
    respuesta = MensajeResponse(**guardado)
    await ws_manager.difundir_a_sala(
        conversacion_id,
        {"evento": "nuevo_mensaje", "mensaje": respuesta.model_dump()},
    )
    return respuesta
