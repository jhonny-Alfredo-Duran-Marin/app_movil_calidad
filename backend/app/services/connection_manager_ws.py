"""Gestor de conexiones WebSocket por sala de conversación 1 a 1."""

from collections import defaultdict

from fastapi import WebSocket


class ConnectionManagerWS:
    """Administra salas activas y difunde mensajes y presencia en tiempo real."""

    def __init__(self) -> None:
        self._salas: dict[int, dict[int, set[WebSocket]]] = defaultdict(
            lambda: defaultdict(set)
        )

    async def conectar(
        self,
        conversacion_id: int,
        usuario_id: int,
        websocket: WebSocket,
    ) -> None:
        """Acepta el WebSocket, lo registra en la sala y notifica presencia."""
        await websocket.accept()
        self._salas[conversacion_id][usuario_id].add(websocket)
        await self.difundir_a_sala(
            conversacion_id,
            {
                "evento": "estado_conexion",
                "usuario_id": usuario_id,
                "en_linea": True,
            },
            excluir=websocket,
        )

    async def desconectar(
        self,
        conversacion_id: int,
        usuario_id: int,
        websocket: WebSocket,
    ) -> None:
        """Elimina la conexión cerrada y notifica si el usuario salió de la sala."""
        sala = self._salas.get(conversacion_id)
        if not sala:
            return

        sockets_usuario = sala.get(usuario_id)
        if sockets_usuario:
            sockets_usuario.discard(websocket)
            if not sockets_usuario:
                sala.pop(usuario_id, None)

        if not sala:
            self._salas.pop(conversacion_id, None)
            return

        if usuario_id not in sala:
            await self.difundir_a_sala(
                conversacion_id,
                {
                    "evento": "estado_conexion",
                    "usuario_id": usuario_id,
                    "en_linea": False,
                },
            )

    def usuarios_en_linea_en_sala(self, conversacion_id: int) -> list[int]:
        """Retorna los IDs de usuarios conectados actualmente a la sala."""
        sala = self._salas.get(conversacion_id, {})
        return [uid for uid, sockets in sala.items() if sockets]

    async def difundir_a_sala(
        self,
        conversacion_id: int,
        payload: dict,
        excluir: WebSocket | None = None,
    ) -> None:
        """Envía un evento JSON a todos los participantes activos en la sala."""
        sala = self._salas.get(conversacion_id)
        if not sala:
            return

        caidos: list[tuple[int, WebSocket]] = []
        for uid, sockets in list(sala.items()):
            for ws in list(sockets):
                if excluir is not None and ws is excluir:
                    continue
                try:
                    await ws.send_json(payload)
                except Exception:
                    caidos.append((uid, ws))

        for uid, ws in caidos:
            sockets_usuario = sala.get(uid)
            if sockets_usuario:
                sockets_usuario.discard(ws)
                if not sockets_usuario:
                    sala.pop(uid, None)
        if not sala:
            self._salas.pop(conversacion_id, None)


ws_manager = ConnectionManagerWS()
