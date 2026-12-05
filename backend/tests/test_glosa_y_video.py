"""Pruebas unitarias de glosas LSB, deletreo (RN02) y ensamblaje FFmpeg."""

from pathlib import Path

import pytest

from app.config import Settings
from app.database import init_db
from app.repositories.clip_repository import ClipRepository
from app.services.glosa_translator_service import GlosaTranslatorService
from app.services.video_ffmpeg_service import VideoFFmpegService
from scripts.seed_clips import seed_clips_if_needed


def test_resolver_rutas_clips_y_deletreo_rn02(test_settings: Settings) -> None:
    """Verifica normalización, frases compuestas, deletreo con Ñ y concatenación FFmpeg."""
    init_db(test_settings.db_path)
    seed_clips_if_needed(test_settings.db_path, test_settings.clips_dir)
    mapa_clips = ClipRepository(test_settings.db_path).obtener_mapa_clips()

    translator = GlosaTranslatorService()

    # Caso 1: Palabra conocida + palabra fuera de catálogo con Ñ -> deletreo (RN02)
    glosas, rutas = translator.resolver_secuencia_clips(
        "¡Hola, Ñandú!",
        mapa_clips,
    )
    assert glosas == ["HOLA", "Ñ", "A", "N", "D", "U"]
    assert len(rutas) == len(glosas)
    assert all(Path(r).is_file() for r in rutas)

    # Caso 2: Frase compuesta y eliminación de stopwords
    glosas_compuestas, _ = translator.resolver_secuencia_clips(
        "Buenos días, por favor ayuda a la Ana",
        mapa_clips,
    )
    assert glosas_compuestas == ["BUENOS_DIAS", "POR_FAVOR", "AYUDA", "A", "N", "A"]

    # Caso 3: Sanitización ante símbolos sin letras válidas
    with pytest.raises(ValueError):
        translator.resolver_secuencia_clips("!!! ??? ---", mapa_clips)

    # Caso 4: Concatenación real sin recodificación (-c copy) en FFmpeg
    ffmpeg_service = VideoFFmpegService()
    nombre_salida, tiempo_ms = ffmpeg_service.concatenar(
        rutas_clips=rutas,
        output_dir=test_settings.output_dir,
        clips_dir=test_settings.clips_dir,
    )
    archivo_generado = test_settings.output_dir / nombre_salida
    assert archivo_generado.is_file()
    assert archivo_generado.stat().st_size > 0
    assert tiempo_ms >= 1

    # Caso 5: Catálogo completo de las 58 clases (frases, profesiones, ciudades y números)
    glosas_catalogo, rutas_catalogo = translator.resolver_secuencia_clips(
        "Yo vivo en La Paz y trabajo de doctor",
        mapa_clips,
    )
    assert glosas_catalogo == ["YO", "VIVO", "LA_PAZ", "TRABAJO", "DOCTOR"]
    assert len(rutas_catalogo) == 5

    glosas_numero, _ = translator.resolver_secuencia_clips("10", mapa_clips)
    assert glosas_numero == ["10"]
