"""Router de traducción bidireccional Señas↔Texto y Texto↔Video (CU-02 y CU-03)."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.config import Settings, get_settings
from app.repositories.clip_repository import ClipRepository
from app.repositories.conversacion_repository import ConversacionRepository
from app.repositories.mensaje_repository import MensajeRepository
from app.schemas.mensaje import MensajeResponse
from app.schemas.traduccion import (
    LandmarksRequest,
    TextoRequest,
    TraduccionTextoResponse,
    TraduccionVideoResponse,
)
from app.services.connection_manager_ws import ws_manager
from app.services.glosa_translator_service import GlosaTranslatorService
from app.services.modelo_lsb_service import ConfianzaInsuficienteError, ModeloLSBService
from app.services.video_ffmpeg_service import VideoFFmpegService

router = APIRouter(prefix="/api/v1/traduccion", tags=["Traducción LSB"])


@router.post("/senas-a-texto", response_model=TraduccionTextoResponse)
async def traducir_senas_a_texto(
    payload: LandmarksRequest,
    settings: Settings = Depends(get_settings),
) -> TraduccionTextoResponse:
    """Traduce landmarks de manos a texto en español y lo difunde por WebSocket."""
    conv_repo = ConversacionRepository(settings.db_path)
    conv = conv_repo.obtener_conversacion(payload.conversacion_id)
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversación no encontrada.",
        )

    remitente_id = payload.remitente_id or int(conv["usuario1_id"])
    if not conv_repo.usuario_pertenece(payload.conversacion_id, remitente_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El usuario no pertenece a esta conversación.",
        )

    modelo_service = ModeloLSBService(
        confidence_threshold=settings.confidence_threshold,
        model_path=settings.model_path,
    )
    try:
        texto_traducido, confianza = modelo_service.predecir(payload.landmarks)
    except (ValueError, ConfianzaInsuficienteError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    mensaje_repo = MensajeRepository(settings.db_path)
    guardado = mensaje_repo.guardar_mensaje(
        conversacion_id=payload.conversacion_id,
        remitente_id=remitente_id,
        tipo_origen="SENA_A_TEXTO",
        contenido_texto=texto_traducido,
        confianza_ia=confianza,
    )
    await ws_manager.difundir_a_sala(
        payload.conversacion_id,
        {
            "evento": "nuevo_mensaje",
            "mensaje": MensajeResponse(**guardado).model_dump(),
        },
    )
    return TraduccionTextoResponse(
        mensaje_id=int(guardado["id"]),
        texto=texto_traducido,
        confianza=confianza,
    )


@router.post("/texto-a-video", response_model=TraduccionVideoResponse)
async def traducir_texto_a_video(
    payload: TextoRequest,
    settings: Settings = Depends(get_settings),
) -> TraduccionVideoResponse:
    """Convierte texto a glosas LSB, ensambla clip .mp4 y difunde por WebSocket."""
    conv_repo = ConversacionRepository(settings.db_path)
    conv = conv_repo.obtener_conversacion(payload.conversacion_id)
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversación no encontrada.",
        )

    remitente_id = payload.remitente_id or int(conv["usuario1_id"])
    if not conv_repo.usuario_pertenece(payload.conversacion_id, remitente_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El usuario no pertenece a esta conversación.",
        )

    clip_repo = ClipRepository(settings.db_path)
    mapa_clips = clip_repo.obtener_mapa_clips()
    glosa_service = GlosaTranslatorService()

    try:
        glosas, rutas_clips = glosa_service.resolver_secuencia_clips(
            payload.texto, mapa_clips
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    ffmpeg_service = VideoFFmpegService()
    try:
        nombre_archivo, tiempo_ms = ffmpeg_service.concatenar(
            rutas_clips=rutas_clips,
            output_dir=settings.output_dir,
            clips_dir=settings.clips_dir,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"No se pudo generar el video en LSB: {exc}",
        ) from exc

    url_video = f"/static/videos_generados/{nombre_archivo}"
    mensaje_repo = MensajeRepository(settings.db_path)
    guardado = mensaje_repo.guardar_mensaje(
        conversacion_id=payload.conversacion_id,
        remitente_id=remitente_id,
        tipo_origen="TEXTO_A_VIDEO",
        contenido_texto=payload.texto,
        url_video=url_video,
        glosas=glosas,
    )
    await ws_manager.difundir_a_sala(
        payload.conversacion_id,
        {
            "evento": "nuevo_mensaje",
            "mensaje": MensajeResponse(**guardado).model_dump(),
        },
    )

    return TraduccionVideoResponse(
        mensaje_id=int(guardado["id"]),
        texto=payload.texto,
        glosas=glosas,
        url_video=url_video,
        tiempo_generacion_ms=tiempo_ms,
    )
