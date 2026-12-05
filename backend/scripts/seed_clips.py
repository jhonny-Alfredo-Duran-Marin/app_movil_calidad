"""Script idempotente para generar clips .mp4 animados de LSB y poblar clips_lsb."""

from pathlib import Path

from app.config import get_settings
from app.database import init_db
from app.repositories.clip_repository import ClipRepository
from app.services.avatar_lsb_renderer import renderizar_clip_avatar_lsb

AVATAR_VERSION = "v2_avatar_480x360"

ALFABETO_LETRAS = (
    list("ABCDEFGHIJKL") + ["LL"] + list("MN") + ["Ñ"] + list("OPQRSTUVWXYZ")
)

NUMEROS_BASE = [str(n) for n in range(1, 11)]

PALABRAS_BASE: list[tuple[str, str]] = [
    ("HOLA", "CORTESIA"),
    ("BUENOS_DIAS", "CORTESIA"),
    ("GRACIAS", "CORTESIA"),
    ("POR_FAVOR", "CORTESIA"),
    ("ADIOS", "CORTESIA"),
    ("PERDON", "CORTESIA"),
    ("YO", "PALABRA"),
    ("MI", "PALABRA"),
    ("ES", "PALABRA"),
    ("NOMBRE", "PALABRA"),
    ("TRABAJO", "PALABRA"),
    ("VIVO", "PALABRA"),
    ("ABOGADO", "PALABRA"),
    ("DOCTOR", "PALABRA"),
    ("ELECTRICISTA", "PALABRA"),
    ("POLICIA", "PALABRA"),
    ("PRESIDENTE", "PALABRA"),
    ("PROFESOR", "PALABRA"),
    ("LA_PAZ", "PALABRA"),
    ("SUCRE", "PALABRA"),
    ("COCHABAMBA", "PALABRA"),
    ("SI", "PALABRA"),
    ("NO", "PALABRA"),
    ("AYUDA", "PALABRA"),
]


def _nombre_archivo_clip(glosa: str, categoria: str) -> str:
    """Devuelve un nombre de archivo ASCII seguro para cada glosa."""
    if glosa.isdigit():
        return f"numero_{glosa}.mp4"
    if categoria == "ALFABETO":
        sufijo = "NN" if glosa == "Ñ" else glosa
        return f"alfabeto_{sufijo}.mp4"
    return f"palabra_{glosa.lower()}.mp4"


def seed_clips_if_needed(db_path: Path, clips_dir: Path) -> int:
    """Crea o regenera los clips animados LSB y sincroniza su registro en clips_lsb."""
    clips_dir.mkdir(parents=True, exist_ok=True)
    clip_repo = ClipRepository(db_path)

    version_file = clips_dir / ".avatar_version"
    version_actual = (
        version_file.read_text(encoding="utf-8").strip()
        if version_file.is_file()
        else ""
    )
    forzar_regeneracion = version_actual != AVATAR_VERSION

    catalogo: list[tuple[str, str]] = (
        [(letra, "ALFABETO") for letra in ALFABETO_LETRAS]
        + [(numero, "ALFABETO") for numero in NUMEROS_BASE]
        + PALABRAS_BASE
    )

    generados = 0
    for glosa, categoria in catalogo:
        nombre_archivo = _nombre_archivo_clip(glosa, categoria)
        ruta_archivo = (clips_dir / nombre_archivo).resolve()

        if forzar_regeneracion or not ruta_archivo.is_file():
            duracion_seg = renderizar_clip_avatar_lsb(ruta_archivo, glosa, categoria)
            generados += 1
        else:
            duracion_seg = 1.0 if (categoria == "ALFABETO" or glosa.isdigit()) else 1.25

        clip_repo.upsert_clip(
            glosa=glosa,
            categoria=categoria,
            ruta_archivo=str(ruta_archivo),
            duracion_seg=duracion_seg,
        )

    if forzar_regeneracion or generados > 0:
        version_file.write_text(AVATAR_VERSION, encoding="utf-8")

    return generados


if __name__ == "__main__":
    settings = get_settings()
    init_db(settings.db_path)
    total = seed_clips_if_needed(settings.db_path, settings.clips_dir)
    print(f"Seed completado ({AVATAR_VERSION}). Clips avatar generados: {total}")
