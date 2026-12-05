"""Configuración centralizada del backend mediante variables de entorno."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parámetros de configuración de la aplicación FastAPI."""

    app_name: str = "API Comunicación Bidireccional LSB"
    app_version: str = "1.0.0"
    db_path: Path = Path("/app/data/lsb.db")
    clips_dir: Path = Path("/app/static/videos_lsb")
    output_dir: Path = Path("/app/static/videos_generados")
    static_dir: Path = Path("/app/static")
    confidence_threshold: float = 0.70
    ai_video_confidence_threshold: float = 0.50
    max_text_length: int = 120
    model_path: Path = Path("/app/models/model_transformer_enco_v4.onnx")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Devuelve la instancia cacheada de configuración."""
    return Settings()
