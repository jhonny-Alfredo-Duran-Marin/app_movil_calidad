"""Router de gestión de conversaciones 1 a 1 entre contactos."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.config import Settings, get_settings
from app.repositories.conversacion_repository import ConversacionRepository
from app.repositories.usuario_repository import UsuarioRepository
from app.schemas.conversacion import (
    ConversacionCrearRequest,
    ConversacionResumenResponse,
)

router = APIRouter(prefix="/api/v1/conversaciones", tags=["Conversaciones"])


@router.post("", response_model=ConversacionResumenResponse)
def crear_o_abrir_conversacion(
    payload: ConversacionCrearRequest,
    settings: Settings = Depends(get_settings),
) -> ConversacionResumenResponse:
    """Inicia o recupera un chat 1 a 1 buscando al contacto por su correo."""
    usuario_repo = UsuarioRepository(settings.db_path)
    origen = usuario_repo.obtener_por_id(payload.usuario_id)
    if origen is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario origen no encontrado.",
        )

    contacto = usuario_repo.obtener_por_correo(str(payload.correo_contacto))
    if contacto is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existe ningún usuario registrado con ese correo.",
        )

    if int(contacto["usuario_id"]) == payload.usuario_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No puedes iniciar una conversación contigo mismo.",
        )

    conv_repo = ConversacionRepository(settings.db_path)
    resumen = conv_repo.obtener_o_crear(
        payload.usuario_id,
        int(contacto["usuario_id"]),
    )
    return ConversacionResumenResponse(**resumen)


@router.get("/usuario/{usuario_id}", response_model=list[ConversacionResumenResponse])
def listar_conversaciones_usuario(
    usuario_id: int,
    settings: Settings = Depends(get_settings),
) -> list[ConversacionResumenResponse]:
    """Devuelve la lista de conversaciones activas de un usuario."""
    usuario_repo = UsuarioRepository(settings.db_path)
    if usuario_repo.obtener_por_id(usuario_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado.",
        )

    conv_repo = ConversacionRepository(settings.db_path)
    lista = conv_repo.listar_por_usuario(usuario_id)
    return [ConversacionResumenResponse(**item) for item in lista]
