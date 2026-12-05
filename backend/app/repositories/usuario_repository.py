"""Repositorio de usuarios con registro por correo y nombre."""

from pathlib import Path

from app.database import get_connection


class UsuarioRepository:
    """Gestiona la persistencia y búsqueda de usuarios."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def buscar_o_crear_por_correo(
        self,
        correo: str,
        nombre: str,
    ) -> tuple[int, str, bool]:
        """Obtiene o crea el usuario por correo y actualiza su nombre y último acceso."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT id, nombre FROM usuarios WHERE correo = ?",
                (correo,),
            ).fetchone()

            if row is None:
                cursor = conn.execute(
                    "INSERT INTO usuarios (correo, nombre) VALUES (?, ?)",
                    (correo, nombre),
                )
                usuario_id = int(cursor.lastrowid)
                nombre_guardado = nombre
                nuevo_usuario = True
            else:
                usuario_id = int(row["id"])
                nombre_guardado = nombre
                conn.execute(
                    """
                    UPDATE usuarios
                    SET nombre = ?, ultimo_acceso = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (nombre_guardado, usuario_id),
                )
                nuevo_usuario = False

            conn.commit()
            return usuario_id, nombre_guardado, nuevo_usuario

    def obtener_por_id(self, usuario_id: int) -> dict | None:
        """Obtiene un usuario por su ID."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT id AS usuario_id, correo, nombre FROM usuarios WHERE id = ?",
                (usuario_id,),
            ).fetchone()
            return dict(row) if row is not None else None

    def obtener_por_correo(self, correo: str) -> dict | None:
        """Obtiene un usuario por su correo exacto."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT id AS usuario_id, correo, nombre FROM usuarios WHERE correo = ?",
                (correo.strip().lower(),),
            ).fetchone()
            return dict(row) if row is not None else None

    def _ejecutar_busqueda_texto(
        self,
        conn,
        texto: str,
        excluir_usuario_id: int | None,
    ) -> list[dict]:
        """Ejecuta la búsqueda parametrizada por coincidencia en correo o nombre."""
        patron = f"%{texto}%"
        if excluir_usuario_id is not None:
            rows = conn.execute(
                """
                SELECT id AS usuario_id, correo, nombre
                FROM usuarios
                WHERE (LOWER(correo) LIKE ? OR LOWER(nombre) LIKE ?) AND id != ?
                ORDER BY nombre ASC
                LIMIT 50
                """,
                (patron, patron, excluir_usuario_id),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id AS usuario_id, correo, nombre
                FROM usuarios
                WHERE LOWER(correo) LIKE ? OR LOWER(nombre) LIKE ?
                ORDER BY nombre ASC
                LIMIT 50
                """,
                (patron, patron),
            ).fetchall()
        return [dict(row) for row in rows]

    def buscar_por_correo(
        self,
        query: str = "",
        excluir_usuario_id: int | None = None,
    ) -> list[dict]:
        """Busca usuarios por correo o nombre (con respaldo ante error de dominio)."""
        limpio = query.strip().lower()
        with get_connection(self.db_path) as conn:
            if not limpio:
                if excluir_usuario_id is not None:
                    rows = conn.execute(
                        """
                        SELECT id AS usuario_id, correo, nombre
                        FROM usuarios
                        WHERE id != ?
                        ORDER BY ultimo_acceso DESC, id DESC
                        LIMIT 50
                        """,
                        (excluir_usuario_id,),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """
                        SELECT id AS usuario_id, correo, nombre
                        FROM usuarios
                        ORDER BY ultimo_acceso DESC, id DESC
                        LIMIT 50
                        """
                    ).fetchall()
                return [dict(row) for row in rows]

            resultados = self._ejecutar_busqueda_texto(
                conn,
                limpio,
                excluir_usuario_id,
            )
            if not resultados and "@" in limpio:
                prefijo = limpio.split("@", 1)[0].strip()
                if len(prefijo) >= 2:
                    resultados = self._ejecutar_busqueda_texto(
                        conn,
                        prefijo,
                        excluir_usuario_id,
                    )
            return resultados
