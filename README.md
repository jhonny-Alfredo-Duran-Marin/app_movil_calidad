# Comunicación Bidireccional LSB (Backend + App Flutter)

Plataforma de mensajería bidireccional en tiempo real (WebSockets) para facilitar la comunicación entre personas con discapacidad auditiva y personas oyentes en **Lengua de Señas Boliviana (LSB)**, alineada con la metodología ICONIX, WCAG 2.2, IEEE 730 e ISO/IEC 25010.

## 1. Levantar en local con Docker Compose

Desde la raíz del proyecto (`calidad/`):

```bash
docker compose up -d --build
```

Al iniciar por primera vez, el backend crea automáticamente la base de datos SQLite en modo WAL (`backend/data/lsb.db`) y genera los clips `.mp4` base de demostración en `backend/static/videos_lsb/`.

- **Frontend Flutter Web:** http://localhost:8080
- **API Healthcheck:** http://localhost:8000/health
- **Documentación interactiva (Swagger UI):** http://localhost:8000/docs

## 2. Ejecutar pruebas unitarias y de integración

### Backend (Pytest + cobertura)

```bash
docker compose exec -T backend pytest --cov=app --cov-report=term-missing -v
```

### Frontend Flutter (`flutter analyze` y `flutter test` vía Docker)

```bash
docker run --rm -e HOME=/tmp -v "${PWD}/mobile:/workspace" -w /workspace ghcr.io/cirruslabs/flutter:stable sh -c "flutter pub get && flutter analyze && flutter test"
```

Para compilar el APK de Android desde Docker:

```bash
docker run --rm -e HOME=/tmp -v "${PWD}/mobile:/workspace" -w /workspace ghcr.io/cirruslabs/flutter:stable flutter build apk --release --dart-define=API_BASE_URL=https://<tu-backend>.up.railway.app
```

## 3. Despliegue en Railway (2 servicios desde el mismo repositorio)

### Servicio 1: `backend` (FastAPI + MediaPipe Holistic + ONNX + FFmpeg)
1. En Railway, crea un nuevo servicio desde tu repositorio de GitHub y configura **Root Directory** = `backend` (detectará automáticamente `backend/Dockerfile` y `backend/railway.json`).
2. Agrega un **Volume** persistente montado en `/app/data` (para conservar `lsb.db`) y, opcionalmente, otro en `/app/static/videos_generados`.
3. Configura estas variables de entorno:
   - `DB_PATH=/app/data/lsb.db`
   - `CLIPS_DIR=/app/static/videos_lsb`
   - `OUTPUT_DIR=/app/static/videos_generados`
   - `MODEL_PATH=/app/models/model_transformer_enco_v4.onnx`
   - `AI_VIDEO_CONFIDENCE_THRESHOLD=0.50`
   - `MAX_TEXT_LENGTH=120`
4. Genera un dominio público en **Settings → Networking** (ej. `https://tu-backend.up.railway.app`).

### Servicio 2: `frontend` (Flutter Web + Proxy Nginx)
1. Crea un segundo servicio en el mismo proyecto de Railway apuntando al mismo repositorio con **Root Directory** = `mobile`.
2. Agrega la variable de entorno:
   - `BACKEND_URL=https://tu-backend.up.railway.app` *(sin barra final `/`)*
3. Genera un dominio público en **Settings → Networking**. Railway inyectará `$PORT` automáticamente y Nginx redirigirá `/api/`, `/ws/` (WebSockets) y `/static/` hacia el backend por HTTPS/WSS.

## 4. Endpoints principales

| Caso de Uso | Método / Canal | Descripción |
| :--- | :--- | :--- |
| `CU-01` | `POST /api/v1/usuarios/acceso` | Registro o ingreso con nombre y correo (`RN01`) |
| `CU-02` | `GET /api/v1/usuarios/buscar`, `POST /api/v1/conversaciones` | Búsqueda de contactos y creación de chat 1 a 1 (`RN02`) |
| `CU-02` | `WS /ws/chat/{conversacion_id}/{usuario_id}` | Canal WebSocket en tiempo real de mensajes y presencia |
| `CU-03` | `POST /api/v1/mensajes/video`, `POST /api/v1/ia/traducir-video` | Extracción de 138 features con MediaPipe Holistic + inferencia Transformer ONNX (58 clases LSB) |
| `CU-04` | `POST /api/v1/mensajes/texto` | Normalización a glosas LSB + respaldo dactilológico (`RN03`) + concatenación FFmpeg (`-c copy`) |
| `CU-06` | `GET /api/v1/mensajes/{conversacion_id}` | Historial cronológico con glosas y URLs de video |

## 5. Detener el entorno local

```bash
docker compose down
```
