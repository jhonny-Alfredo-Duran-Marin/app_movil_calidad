"""Pruebas unitarias para el reconocimiento de señas a texto y umbral RN03."""

from fastapi.testclient import TestClient


def _landmarks_validos() -> list[list[list[float]]]:
    """Genera 5 fotogramas de 21 puntos con dispersión realista de mano."""
    frame = [[(i % 5) * 0.12, (i // 5) * 0.14, 0.02 * (i % 3)] for i in range(21)]
    return [frame for _ in range(5)]


def _landmarks_colapsados() -> list[list[list[float]]]:
    """Genera fotogramas con puntos prácticamente idénticos (baja confianza < 0.70)."""
    frame = [[0.5, 0.5, 0.0] for _ in range(21)]
    return [frame for _ in range(5)]


def test_umbral_confianza_menor_70_rn03(client: TestClient) -> None:
    """Verifica rechazo con confianza < 0.70, rechazo sin manos y traducción válida."""
    sordo = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "usuario.sordo@ejemplo.com", "nombre": "Carlos"},
    ).json()
    client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "usuario.oyente@ejemplo.com", "nombre": "Lucía"},
    )
    conv_id = client.post(
        "/api/v1/conversaciones",
        json={
            "usuario_id": sordo["usuario_id"],
            "correo_contacto": "usuario.oyente@ejemplo.com",
        },
    ).json()["conversacion_id"]

    # 1. Sin manos detectadas -> HTTP 422
    resp_vacio = client.post(
        "/api/v1/traduccion/senas-a-texto",
        json={
            "conversacion_id": conv_id,
            "remitente_id": sordo["usuario_id"],
            "landmarks": [],
        },
    )
    assert resp_vacio.status_code == 422

    # 2. Confianza menor al umbral 0.70 (RN03) -> HTTP 422
    resp_baja_confianza = client.post(
        "/api/v1/traduccion/senas-a-texto",
        json={
            "conversacion_id": conv_id,
            "remitente_id": sordo["usuario_id"],
            "landmarks": _landmarks_colapsados(),
        },
    )
    assert resp_baja_confianza.status_code == 422
    assert "Confianza insuficiente" in resp_baja_confianza.json()["detail"]

    # 3. Landmarks válidos con confianza >= 0.70 -> HTTP 200 y persistencia
    resp_ok = client.post(
        "/api/v1/traduccion/senas-a-texto",
        json={
            "conversacion_id": conv_id,
            "remitente_id": sordo["usuario_id"],
            "landmarks": _landmarks_validos(),
        },
    )
    assert resp_ok.status_code == 200
    data = resp_ok.json()
    assert data["mensaje_id"] > 0
    assert data["confianza"] >= 0.70
    assert isinstance(data["texto"], str) and len(data["texto"]) > 0
