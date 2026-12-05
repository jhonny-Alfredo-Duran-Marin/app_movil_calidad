"""Pruebas de conversaciones 1 a 1 y envío de mensajes de texto y video."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings


def test_conversaciones_y_mensajeria_dos_usuarios(
    client: TestClient,
    test_settings: Settings,
) -> None:
    """Valida chat 1 a 1 entre dos usuarios, envío de texto y carga de video."""
    ana = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "ana@uagrm.edu.bo", "nombre": "Ana"},
    ).json()
    juan = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "juan@uagrm.edu.bo", "nombre": "Juan"},
    ).json()

    # No permite chat consigo mismo (422) ni con correo inexistente (404)
    assert (
        client.post(
            "/api/v1/conversaciones",
            json={"usuario_id": ana["usuario_id"], "correo_contacto": "ana@uagrm.edu.bo"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/conversaciones",
            json={
                "usuario_id": ana["usuario_id"],
                "correo_contacto": "nadie@uagrm.edu.bo",
            },
        ).status_code
        == 404
    )

    # Ana inicia conversación buscando a Juan por correo
    resp_conv = client.post(
        "/api/v1/conversaciones",
        json={"usuario_id": ana["usuario_id"], "correo_contacto": "juan@uagrm.edu.bo"},
    )
    assert resp_conv.status_code == 200
    conv = resp_conv.json()
    conv_id = conv["conversacion_id"]
    assert conv["contacto_nombre"] == "Juan"

    # Ana envía un mensaje de texto con generación de video LSB
    resp_txt = client.post(
        "/api/v1/mensajes/texto",
        json={
            "conversacion_id": conv_id,
            "remitente_id": ana["usuario_id"],
            "texto": "Hola Juan",
            "generar_video_lsb": True,
        },
    )
    assert resp_txt.status_code == 200
    msg_txt = resp_txt.json()
    assert msg_txt["remitente_id"] == ana["usuario_id"]
    assert msg_txt["remitente_nombre"] == "Ana"
    assert msg_txt["tipo_origen"] == "TEXTO_A_VIDEO"
    assert msg_txt["url_video"].startswith("/static/videos_generados/")

    # Juan envía un video grabado en señas (multipart/form-data)
    clip_muestra = Path(test_settings.clips_dir / "palabra_hola.mp4").read_bytes()
    resp_vid = client.post(
        "/api/v1/mensajes/video",
        data={
            "conversacion_id": str(conv_id),
            "remitente_id": str(juan["usuario_id"]),
            "texto_opcional": "Hola Ana (seña grabada)",
        },
        files={"video": ("sena.mp4", clip_muestra, "video/mp4")},
    )
    assert resp_vid.status_code == 200
    msg_vid = resp_vid.json()
    assert msg_vid["remitente_id"] == juan["usuario_id"]
    assert msg_vid["remitente_nombre"] == "Juan"
    assert msg_vid["tipo_origen"] == "VIDEO_SENA"
    assert msg_vid["url_video"].startswith("/static/videos_generados/")

    # El video subido es descargable por el otro usuario
    assert client.get(msg_vid["url_video"]).status_code == 200

    # Juan ve la conversación en su bandeja de chats con el último mensaje
    chats_juan = client.get(
        f"/api/v1/conversaciones/usuario/{juan['usuario_id']}"
    ).json()
    assert len(chats_juan) == 1
    assert chats_juan[0]["contacto_nombre"] == "Ana"
    assert chats_juan[0]["ultimo_mensaje"] == "Hola Ana (seña grabada)"

    # Historial cronológico visible para ambos
    historial = client.get(f"/api/v1/mensajes/{conv_id}").json()
    assert len(historial) == 2
    assert historial[0]["remitente_nombre"] == "Ana"
    assert historial[1]["remitente_nombre"] == "Juan"
