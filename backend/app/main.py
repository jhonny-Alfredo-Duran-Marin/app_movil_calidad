"""Punto de entrada de la aplicación FastAPI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import init_db
from app.routers import conversaciones, ia, mensajes, traduccion, usuarios, ws_chat
from scripts.seed_clips import seed_clips_if_needed


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inicializa la base de datos SQLite y los clips base al arrancar el servidor."""
    settings = get_settings()
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    settings.clips_dir.mkdir(parents=True, exist_ok=True)
    init_db(settings.db_path)
    seed_clips_if_needed(settings.db_path, settings.clips_dir)
    yield


def create_app() -> FastAPI:
    """Construye y configura la instancia principal de FastAPI."""
    settings = get_settings()
    settings.static_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    settings.clips_dir.mkdir(parents=True, exist_ok=True)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Servicio REST para la comunicación bidireccional tipo mensajería entre "
            "personas con discapacidad auditiva y personas oyentes en Lengua de Señas "
            "Boliviana (LSB)."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.mount(
        "/static",
        StaticFiles(directory=str(settings.static_dir)),
        name="static",
    )

    application.include_router(usuarios.router)
    application.include_router(conversaciones.router)
    application.include_router(mensajes.router)
    application.include_router(traduccion.router)
    application.include_router(ia.router)
    application.include_router(ws_chat.router)

    @application.get("/health", tags=["Sistema"])
    def healthcheck() -> dict[str, str]:
        """Verifica que el servicio backend se encuentra operativo."""
        return {"status": "ok"}

    return application


app = create_app()
