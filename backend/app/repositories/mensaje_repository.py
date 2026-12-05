"""Repositorio de mensajes de conversación con remitente y glosas LSB."""

import json
from pathlib import Path

from app.database import get_connection


class MensajeRepository:
    """Persiste y consulta los mensajes intercambiados en una conversación."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    @staticmethod
    def _row_a_dict(row) -> dict:
        """Convierte una fila SQLite a diccionario deserializando las glosas JSON."""
        data = dict(row)
        raw_glosas = data.get("glosas")
        if isinstance(raw_glosas, str) and raw_glosas:
            try:
                parsed = json.loads(raw_glosas)
                data["glosas"] = [str(g) for g in parsed] if isinstance(parsed, list) else []
            except json.JSONDecodeError:
                data["glosas"] = []
        else:
            data["glosas"] = []
        return data

    def guardar_mensaje(
        self,
        conversacion_id: int,
        remitente_id: int,
        tipo_origen: str,
        contenido_texto: str,
        url_video: str | None = None,
        glosas: list[str] | None = None,
        confianza_ia: float | None = None,
    ) -> dict:
        """Inserta un mensaje y retorna el registro completo con nombre del remitente."""
        glosas_json = json.dumps(glosas, ensure_ascii=False) if glosas else None
        with get_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO mensajes (
                    conversacion_id, remitente_id, tipo_origen,
                    contenido_texto, url_video, glosas, confianza_ia
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conversacion_id,
                    remitente_id,
                    tipo_origen,
                    contenido_texto,
                    url_video,
                    glosas_json,
                    confianza_ia,
                ),
            )
            mensaje_id = int(cursor.lastrowid)
            conn.commit()
            row = conn.execute(
                """
                SELECT
                    m.id,
                    m.conversacion_id,
                    m.remitente_id,
                    u.nombre AS remitente_nombre,
                    m.tipo_origen,
                    m.contenido_texto,
                    m.url_video,
                    m.glosas,
                    m.confianza_ia,
                    m.fecha_hora
                FROM mensajes m
                JOIN usuarios u ON u.id = m.remitente_id
                WHERE m.id = ?
                """,
                (mensaje_id,),
            ).fetchone()
            return self._row_a_dict(row)

    def listar_por_conversacion(self, conversacion_id: int) -> list[dict]:
        """Devuelve el historial cronológico completo de una conversación."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT
                    m.id,
                    m.conversacion_id,
                    m.remitente_id,
                    u.nombre AS remitente_nombre,
                    m.tipo_origen,
                    m.contenido_texto,
                    m.url_video,
                    m.glosas,
                    m.confianza_ia,
                    m.fecha_hora
                FROM mensajes m
                JOIN usuarios u ON u.id = m.remitente_id
                WHERE m.conversacion_id = ?
                ORDER BY m.id ASC
                """,
                (conversacion_id,),
            ).fetchall()
            return [self._row_a_dict(row) for row in rows]
