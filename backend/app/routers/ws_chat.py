"""Router WebSocket para mensajería y estado en tiempo real."""

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.config import Settings, get_settings
from app.repositories.conversacion_repository import ConversacionRepository
from app.services.connection_manager_ws import ws_manager

router = APIRouter(tags=["WebSocket Chat"])


@router.websocket("/ws/chat/{conversacion_id}/{usuario_id}")
async def websocket_chat(
    websocket: WebSocket,
    conversacion_id: int,
    usuario_id: int,
    settings: Settings = Depends(get_settings),
) -> None:
    """Canal WebSocket persistente para recibir mensajes y presencia en vivo."""
    conv_repo = ConversacionRepository(settings.db_path)
    if not conv_repo.usuario_pertenece(conversacion_id, usuario_id):
        await websocket.accept()
        await websocket.close(code=4403, reason="No autorizado en esta conversación")
        return

    await ws_manager.conectar(conversacion_id, usuario_id, websocket)
    try:
        await websocket.send_json(
            {
                "evento": "conectado",
                "conversacion_id": conversacion_id,
                "usuarios_en_linea": ws_manager.usuarios_en_linea_en_sala(
                    conversacion_id
                ),
            }
        )
        while True:
            texto = await websocket.receive_text()
            if texto.strip() == "ping":
                await websocket.send_json({"evento": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.desconectar(conversacion_id, usuario_id, websocket)
