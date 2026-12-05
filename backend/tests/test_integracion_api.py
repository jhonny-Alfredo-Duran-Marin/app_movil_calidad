"""Pruebas de integración del flujo completo de comunicación bidireccional."""

from fastapi.testclient import TestClient


def test_flujo_completo_comunicacion_bidireccional(client: TestClient) -> None:
    """Valida CU-01 (2 usuarios) -> CU-02 -> CU-03 -> descarga .mp4 -> CU-05 -> RN04."""
    # CU-01: Registro con correo + nombre
    ana = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "ana@uagrm.edu.bo", "nombre": "Ana"},
    ).json()
    juan = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "juan@uagrm.edu.bo", "nombre": "Juan"},
    ).json()
    conv_id = client.post(
        "/api/v1/conversaciones",
        json={
            "usuario_id": ana["usuario_id"],
            "correo_contacto": "juan@uagrm.edu.bo",
        },
    ).json()["conversacion_id"]

    # CU-02: Señas a texto
    landmarks = [
        [[(i % 5) * 0.11, (i // 5) * 0.13, 0.01 * i] for i in range(21)]
        for _ in range(4)
    ]
    resp_sena = client.post(
        "/api/v1/traduccion/senas-a-texto",
        json={
            "conversacion_id": conv_id,
            "remitente_id": ana["usuario_id"],
            "landmarks": landmarks,
        },
    )
    assert resp_sena.status_code == 200

    # CU-03: Texto a video en LSB con deletreo automático
    resp_video = client.post(
        "/api/v1/traduccion/texto-a-video",
        json={
            "conversacion_id": conv_id,
            "remitente_id": juan["usuario_id"],
            "texto": "Hola Ana",
        },
    )
    assert resp_video.status_code == 200
    video_data = resp_video.json()
    assert video_data["glosas"] == ["HOLA", "A", "N", "A"]
    assert video_data["url_video"].startswith("/static/videos_generados/")

    # Descarga del clip .mp4 generado (CU-04)
    resp_static = client.get(video_data["url_video"])
    assert resp_static.status_code == 200
    assert len(resp_static.content) > 0

    # CU-05: Historial cronológico completo con remitentes
    resp_historial = client.get(f"/api/v1/mensajes/{conv_id}")
    assert resp_historial.status_code == 200
    historial = resp_historial.json()
    assert len(historial) == 2
    assert historial[0]["tipo_origen"] == "SENA_A_TEXTO"
    assert historial[0]["remitente_nombre"] == "Ana"
    assert historial[1]["tipo_origen"] == "TEXTO_A_VIDEO"
    assert historial[1]["remitente_nombre"] == "Juan"
    assert historial[1]["url_video"] == video_data["url_video"]

    # RN04: Texto mayor a 120 caracteres debe retornar HTTP 422
    resp_largo = client.post(
        "/api/v1/traduccion/texto-a-video",
        json={
            "conversacion_id": conv_id,
            "remitente_id": juan["usuario_id"],
            "texto": "a" * 121,
        },
    )
    assert resp_largo.status_code == 422

    # Conversación inexistente debe retornar HTTP 404
    resp_404 = client.get("/api/v1/mensajes/999999")
    assert resp_404.status_code == 404
