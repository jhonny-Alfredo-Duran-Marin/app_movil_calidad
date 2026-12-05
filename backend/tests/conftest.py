"""Fixtures compartidas para pruebas unitarias y de integración."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app


@pytest.fixture(scope="session")
def session_static_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Directorio estático de sesión para reutilizar los clips .mp4 generados."""
    static_dir = tmp_path_factory.mktemp("static")
    (static_dir / "videos_lsb").mkdir(parents=True, exist_ok=True)
    (static_dir / "videos_generados").mkdir(parents=True, exist_ok=True)
    return static_dir


@pytest.fixture()
def test_settings(
    tmp_path: Path,
    session_static_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Settings:
    """Configura un entorno aislado por prueba con base de datos SQLite temporal."""
    db_path = tmp_path / "test_lsb.db"
    clips_dir = session_static_dir / "videos_lsb"
    output_dir = session_static_dir / "videos_generados"

    monkeypatch.setenv("DB_PATH", str(db_path))
    monkeypatch.setenv("CLIPS_DIR", str(clips_dir))
    monkeypatch.setenv("OUTPUT_DIR", str(output_dir))
    monkeypatch.setenv("STATIC_DIR", str(session_static_dir))
    monkeypatch.setenv("CONFIDENCE_THRESHOLD", "0.70")
    monkeypatch.setenv("MAX_TEXT_LENGTH", "120")

    get_settings.cache_clear()
    settings = get_settings()
    yield settings
    get_settings.cache_clear()


@pytest.fixture()
def client(test_settings: Settings) -> TestClient:
    """Cliente HTTP de pruebas conectado a una instancia aislada de FastAPI."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
