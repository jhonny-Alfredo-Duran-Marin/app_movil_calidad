"""Repositorio del catálogo de clips pre-renderizados en LSB."""

from pathlib import Path

from app.database import get_connection


class ClipRepository:
    """Consulta y registra los clips .mp4 asociados a glosas LSB."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def obtener_por_glosa(self, glosa: str) -> dict | None:
        """Busca un clip por su glosa normalizada."""
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT id, glosa, categoria, ruta_archivo, duracion_seg FROM clips_lsb WHERE glosa = ?",
                (glosa,),
            ).fetchone()
            return dict(row) if row is not None else None

    def obtener_mapa_clips(self) -> dict[str, str]:
        """Retorna un diccionario {glosa: ruta_archivo} con todo el catálogo."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute("SELECT glosa, ruta_archivo FROM clips_lsb").fetchall()
            return {str(row["glosa"]): str(row["ruta_archivo"]) for row in rows}

    def upsert_clip(
        self,
        glosa: str,
        categoria: str,
        ruta_archivo: str,
        duracion_seg: float = 0.5,
    ) -> None:
        """Inserta o actualiza un clip en el catálogo."""
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO clips_lsb (glosa, categoria, ruta_archivo, duracion_seg)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(glosa) DO UPDATE SET
                    categoria = excluded.categoria,
                    ruta_archivo = excluded.ruta_archivo,
                    duracion_seg = excluded.duracion_seg
                """,
                (glosa, categoria, ruta_archivo, duracion_seg),
            )
            conn.commit()
