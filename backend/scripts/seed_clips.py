"""Script idempotente para generar clips .mp4 base de LSB y poblar clips_lsb."""

import subprocess
from pathlib import Path

from app.config import get_settings
from app.database import init_db
from app.repositories.clip_repository import ClipRepository

ALFABETO_LETRAS = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ") + ["Ñ"]

PALABRAS_BASE: list[tuple[str, str]] = [
    ("HOLA", "CORTESIA"),
    ("GRACIAS", "CORTESIA"),
    ("POR_FAVOR", "CORTESIA"),
    ("ADIOS", "CORTESIA"),
    ("BUENOS_DIAS", "CORTESIA"),
    ("PERDON", "CORTESIA"),
    ("SI", "PALABRA"),
    ("NO", "PALABRA"),
    ("AYUDA", "PALABRA"),
    ("NOMBRE", "PALABRA"),
]

PALETA_COLORES = (
    "0x1E3A8A",
    "0x0F766E",
    "0x047857",
    "0x4338CA",
    "0x7C2D12",
    "0x334155",
)


def _nombre_archivo_clip(glosa: str, categoria: str) -> str:
    """Devuelve un nombre de archivo ASCII seguro para cada glosa."""
    if categoria == "ALFABETO":
        sufijo = "NN" if glosa == "Ñ" else glosa
        return f"alfabeto_{sufijo}.mp4"
    return f"palabra_{glosa.lower()}.mp4"


def _generar_clip_placeholder(destino: Path, color_hex: str) -> None:
    """Genera un clip .mp4 estandarizado (320x240, 24fps, H.264, sin audio)."""
    comando = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c={color_hex}:s=320x240:d=0.5:r=24",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(destino),
    ]
    resultado = subprocess.run(comando, capture_output=True, text=True, check=False)
    if resultado.returncode != 0:
        raise RuntimeError(
            f"No se pudo generar el clip base {destino.name}: {resultado.stderr.strip()}"
        )


def seed_clips_if_needed(db_path: Path, clips_dir: Path) -> int:
    """Crea los clips base faltantes y sincroniza su registro en la tabla clips_lsb."""
    clips_dir.mkdir(parents=True, exist_ok=True)
    clip_repo = ClipRepository(db_path)

    catalogo: list[tuple[str, str]] = [
        (letra, "ALFABETO") for letra in ALFABETO_LETRAS
    ] + PALABRAS_BASE

    generados = 0
    for idx, (glosa, categoria) in enumerate(catalogo):
        nombre_archivo = _nombre_archivo_clip(glosa, categoria)
        ruta_archivo = (clips_dir / nombre_archivo).resolve()
        if not ruta_archivo.is_file():
            color = PALETA_COLORES[idx % len(PALETA_COLORES)]
            _generar_clip_placeholder(ruta_archivo, color)
            generados += 1

        clip_repo.upsert_clip(
            glosa=glosa,
            categoria=categoria,
            ruta_archivo=str(ruta_archivo),
            duracion_seg=0.5,
        )

    return generados


if __name__ == "__main__":
    settings = get_settings()
    init_db(settings.db_path)
    total = seed_clips_if_needed(settings.db_path, settings.clips_dir)
    print(f"Seed completado. Clips nuevos generados: {total}")
