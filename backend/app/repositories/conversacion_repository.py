"""Repositorio de conversaciones 1 a 1 entre dos usuarios."""

from pathlib import Path

from app.database import get_connection


class ConversacionRepository:
    """Gestiona chats entre pares de usuarios identificados por correo."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def obtener_o_crear(self, usuario_a_id: int, usuario_b_id: int) -> dict:
        """Obtiene o crea la conversación canónica entre dos usuarios."""
        u1 = min(usuario_a_id, usuario_b_id)
        u2 = max(usuario_a_id, usuario_b_id)

        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT id FROM conversaciones
                WHERE usuario1_id = ? AND usuario2_id = ?
                """,
                (u1, u2),
            ).fetchone()

            if row is None:
                cursor = conn.execute(
                    """
                    INSERT INTO conversaciones (usuario1_id, usuario2_id, estado)
                    VALUES (?, ?, 'ACTIVA')
                    """,
                    (u1, u2),
                )
                conversacion_id = int(cursor.lastrowid)
                conn.commit()
            else:
                conversacion_id = int(row["id"])

            resumen = conn.execute(
                """
                SELECT
                    c.id AS conversacion_id,
                    u.id AS contacto_id,
                    u.nombre AS contacto_nombre,
                    u.correo AS contacto_correo,
                    (
                        SELECT m.contenido_texto
                        FROM mensajes m
                        WHERE m.conversacion_id = c.id
                        ORDER BY m.id DESC
                        LIMIT 1
                    ) AS ultimo_mensaje,
                    (
                        SELECT m.fecha_hora
                        FROM mensajes m
                        WHERE m.conversacion_id = c.id
                        ORDER BY m.id DESC
                        LIMIT 1
                    ) AS fecha_ultimo_mensaje,
                    c.estado AS estado
                FROM conversaciones c
                JOIN usuarios u ON u.id = ?
                WHERE c.id = ?
                """,
                (usuario_b_id, conversacion_id),
            ).fetchone()
            return dict(resumen)

    def listar_por_usuario(self, usuario_id: int) -> list[dict]:
        """Lista todas las conversaciones en las que participa un usuario."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT
                    c.id AS conversacion_id,
                    u.id AS contacto_id,
                    u.nombre AS contacto_nombre,
                    u.correo AS contacto_correo,
                    (
                        SELECT m.contenido_texto
                        FROM mensajes m
                        WHERE m.conversacion_id = c.id
                        ORDER BY m.id DESC
                        LIMIT 1
                    ) AS ultimo_mensaje,
                    (
                        SELECT m.fecha_hora
                        FROM mensajes m
                        WHERE m.conversacion_id = c.id
                        ORDER BY m.id DESC
                        LIMIT 1
                    ) AS fecha_ultimo_mensaje,
                    c.estado AS estado
                FROM conversaciones c
                JOIN usuarios u
                  ON u.id = CASE
                      WHEN c.usuario1_id = ? THEN c.usuario2_id
                      ELSE c.usuario1_id
                  END
                WHERE c.usuario1_id = ? OR c.usuario2_id = ?
                ORDER BY COALESCE(fecha_ultimo_mensaje, c.fecha_inicio) DESC, c.id DESC
                """,
                (usuario_id, usuario_id, usuario_id),
            ).fetchall()
            return [dict(row) for row in rows]

    def obtener_conversacion(self, conversacion_id: int) -> dict | None:
        """Devuelve la conversación por su ID."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT id, usuario1_id, usuario2_id, fecha_inicio, estado
                FROM conversaciones
                WHERE id = ?
                """,
                (conversacion_id,),
            ).fetchone()
            return dict(row) if row is not None else None

    def usuario_pertenece(self, conversacion_id: int, usuario_id: int) -> bool:
        """Verifica si el usuario participa en la conversación indicada."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT 1 FROM conversaciones
                WHERE id = ? AND (usuario1_id = ? OR usuario2_id = ?)
                """,
                (conversacion_id, usuario_id, usuario_id),
            ).fetchone()
            return row is not None
