"""Gestión de conexión e inicialización del esquema SQLite en modo WAL."""

import sqlite3
from pathlib import Path


def get_connection(db_path: Path) -> sqlite3.Connection:
    """Abre una conexión SQLite configurada con WAL, Row factory y claves foráneas."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def _columnas_tabla(conn: sqlite3.Connection, tabla: str) -> set[str]:
    """Devuelve el conjunto de columnas existentes para una tabla SQLite."""
    rows = conn.execute(f"PRAGMA table_info({tabla})").fetchall()
    return {str(row["name"]) for row in rows}


def init_db(db_path: Path) -> None:
    """Crea o migra las tablas principales de la base de datos."""
    with get_connection(db_path) as conn:
        cols_usuarios = _columnas_tabla(conn, "usuarios")
        cols_conv = _columnas_tabla(conn, "conversaciones")
        cols_msg = _columnas_tabla(conn, "mensajes")

        requiere_migracion = (
            (bool(cols_usuarios) and "nombre" not in cols_usuarios)
            or (bool(cols_conv) and "usuario1_id" not in cols_conv)
            or (bool(cols_msg) and "remitente_id" not in cols_msg)
        )
        if requiere_migracion:
            conn.executescript(
                """
                PRAGMA foreign_keys=OFF;
                DROP TABLE IF EXISTS mensajes;
                DROP TABLE IF EXISTS conversaciones;
                DROP TABLE IF EXISTS usuarios;
                PRAGMA foreign_keys=ON;
                """
            )

        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                correo VARCHAR(255) NOT NULL UNIQUE,
                nombre VARCHAR(100) NOT NULL,
                fecha_registro TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                ultimo_acceso TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS conversaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario1_id INTEGER NOT NULL,
                usuario2_id INTEGER NOT NULL,
                fecha_inicio TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                estado VARCHAR(20) NOT NULL DEFAULT 'ACTIVA',
                UNIQUE(usuario1_id, usuario2_id),
                FOREIGN KEY (usuario1_id) REFERENCES usuarios(id) ON DELETE CASCADE,
                FOREIGN KEY (usuario2_id) REFERENCES usuarios(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS mensajes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversacion_id INTEGER NOT NULL,
                remitente_id INTEGER NOT NULL,
                tipo_origen VARCHAR(20) NOT NULL
                    CHECK (tipo_origen IN ('SENA_A_TEXTO', 'TEXTO_A_VIDEO', 'TEXTO', 'VIDEO_SENA')),
                contenido_texto TEXT NOT NULL,
                url_video VARCHAR(255),
                glosas TEXT,
                confianza_ia FLOAT,
                fecha_hora TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversacion_id) REFERENCES conversaciones(id) ON DELETE CASCADE,
                FOREIGN KEY (remitente_id) REFERENCES usuarios(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS clips_lsb (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                glosa VARCHAR(50) NOT NULL UNIQUE,
                categoria VARCHAR(30) NOT NULL
                    CHECK (categoria IN ('ALFABETO', 'CORTESIA', 'PALABRA')),
                ruta_archivo VARCHAR(255) NOT NULL,
                duracion_seg FLOAT NOT NULL DEFAULT 0.5
            );
            """
        )

        cols_msg_actual = _columnas_tabla(conn, "mensajes")
        if "glosas" not in cols_msg_actual:
            conn.execute("ALTER TABLE mensajes ADD COLUMN glosas TEXT;")

        conn.commit()
