"""Router de acceso por correo+nombre y búsqueda de contactos por correo."""

from fastapi import APIRouter, Depends, Query

from app.config import Settings, get_settings
from app.repositories.usuario_repository import UsuarioRepository
from app.schemas.usuario import (
    UsuarioAccesoRequest,
    UsuarioPublicoResponse,
    UsuarioResponse,
)

router = APIRouter(prefix="/api/v1/usuarios", tags=["Usuarios"])


@router.post("/acceso", response_model=UsuarioResponse)
def acceder_por_correo(
    payload: UsuarioAccesoRequest,
    settings: Settings = Depends(get_settings),
) -> UsuarioResponse:
    """Registra o recupera la sesión del usuario con correo y nombre (sin teléfono)."""
    repo = UsuarioRepository(settings.db_path)
    usuario_id, nombre_guardado, nuevo_usuario = repo.buscar_o_crear_por_correo(
        str(payload.correo),
        payload.nombre,
    )
    return UsuarioResponse(
        usuario_id=usuario_id,
        correo=str(payload.correo),
        nombre=nombre_guardado,
        nuevo_usuario=nuevo_usuario,
    )


@router.get("/buscar", response_model=list[UsuarioPublicoResponse])
def buscar_usuarios_por_correo(
    correo: str = Query(default="", max_length=255),
    excluir_usuario_id: int | None = Query(default=None, gt=0),
    settings: Settings = Depends(get_settings),
) -> list[UsuarioPublicoResponse]:
    """Busca usuarios por correo/nombre o lista contactos disponibles si está vacío."""
    repo = UsuarioRepository(settings.db_path)
    resultados = repo.buscar_por_correo(correo, excluir_usuario_id=excluir_usuario_id)
    return [UsuarioPublicoResponse(**item) for item in resultados]
