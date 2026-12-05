"""Pruebas de mensajería en tiempo real y presencia mediante WebSockets."""

from fastapi.testclient import TestClient
import pytest
from starlette.websockets import WebSocketDisconnect


def test_websocket_chat_tiempo_real_y_presencia(client: TestClient) -> None:
    """Valida conexión de dos usuarios, ping/pong, difusión de mensajes y autorización."""
    ana = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "ana.ws@uagrm.edu.bo", "nombre": "Ana"},
    ).json()
    juan = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "juan.ws@uagrm.edu.bo", "nombre": "Juan"},
    ).json()
    extrano = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "extrano.ws@uagrm.edu.bo", "nombre": "Extraño"},
    ).json()

    conv_id = client.post(
        "/api/v1/conversaciones",
        json={
            "usuario_id": ana["usuario_id"],
            "correo_contacto": "juan.ws@uagrm.edu.bo",
        },
    ).json()["conversacion_id"]

    # Usuario que no pertenece a la sala debe ser rechazado con código 4403
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(
            f"/ws/chat/{conv_id}/{extrano['usuario_id']}"
        ) as ws_extrano:
            ws_extrano.receive_json()
    assert exc_info.value.code == 4403

    # Conexión simultánea de Ana y Juan
    with client.websocket_connect(
        f"/ws/chat/{conv_id}/{juan['usuario_id']}"
    ) as ws_juan:
        evento_juan = ws_juan.receive_json()
        assert evento_juan["evento"] == "conectado"
        assert juan["usuario_id"] in evento_juan["usuarios_en_linea"]

        ws_juan.send_text("ping")
        assert ws_juan.receive_json() == {"evento": "pong"}

        with client.websocket_connect(
            f"/ws/chat/{conv_id}/{ana['usuario_id']}"
        ) as ws_ana:
            evento_ana = ws_ana.receive_json()
            assert evento_ana["evento"] == "conectado"
            assert ana["usuario_id"] in evento_ana["usuarios_en_linea"]

            presencia_en_juan = ws_juan.receive_json()
            assert presencia_en_juan["evento"] == "estado_conexion"
            assert presencia_en_juan["usuario_id"] == ana["usuario_id"]
            assert presencia_en_juan["en_linea"] is True

            # Ana envía texto -> Juan recibe el mensaje en tiempo real con sus glosas
            resp = client.post(
                "/api/v1/mensajes/texto",
                json={
                    "conversacion_id": conv_id,
                    "remitente_id": ana["usuario_id"],
                    "texto": "Hola Juan",
                    "generar_video_lsb": True,
                },
            )
            assert resp.status_code == 200

            push_juan = ws_juan.receive_json()
            assert push_juan["evento"] == "nuevo_mensaje"
            assert push_juan["mensaje"]["contenido_texto"] == "Hola Juan"
            assert push_juan["mensaje"]["glosas"] == ["HOLA", "J", "U", "A", "N"]
            assert push_juan["mensaje"]["url_video"].startswith(
                "/static/videos_generados/"
            )
