"""Pruebas unitarias para registro con correo+nombre y búsqueda de contactos."""

from fastapi.testclient import TestClient


def test_acceder_por_correo_valido_e_invalido(client: TestClient) -> None:
    """Valida registro nuevo, recuperación por correo, búsqueda y rechazo inválido."""
    resp_nuevo = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "  Ana.Perez@Ejemplo.COM  ", "nombre": "  Ana Pérez  "},
    )
    assert resp_nuevo.status_code == 200
    data_nuevo = resp_nuevo.json()
    assert data_nuevo["correo"] == "ana.perez@ejemplo.com"
    assert data_nuevo["nombre"] == "Ana Pérez"
    assert data_nuevo["nuevo_usuario"] is True
    assert data_nuevo["usuario_id"] > 0

    # Segundo ingreso con el mismo correo recupera el usuario (RN01)
    resp_existente = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "ana.perez@ejemplo.com", "nombre": "Ana Pérez"},
    )
    assert resp_existente.status_code == 200
    data_existente = resp_existente.json()
    assert data_existente["nuevo_usuario"] is False
    assert data_existente["usuario_id"] == data_nuevo["usuario_id"]

    # Segundo usuario para validar búsqueda por correo
    resp_juan = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "juan.lopez@uagrm.edu.bo", "nombre": "Juan López"},
    )
    assert resp_juan.status_code == 200

    resp_buscar = client.get(
        "/api/v1/usuarios/buscar",
        params={"correo": "juan", "excluir_usuario_id": data_nuevo["usuario_id"]},
    )
    assert resp_buscar.status_code == 200
    encontrados = resp_buscar.json()
    assert len(encontrados) == 1
    assert encontrados[0]["correo"] == "juan.lopez@uagrm.edu.bo"
    assert encontrados[0]["nombre"] == "Juan López"

    # Búsqueda por nombre, con error tipográfico en dominio y listado vacío
    por_nombre = client.get(
        "/api/v1/usuarios/buscar",
        params={"correo": "López", "excluir_usuario_id": data_nuevo["usuario_id"]},
    ).json()
    assert len(por_nombre) == 1

    por_typo = client.get(
        "/api/v1/usuarios/buscar",
        params={
            "correo": "juan.lopez@uagmr.edu.bo",
            "excluir_usuario_id": data_nuevo["usuario_id"],
        },
    ).json()
    assert len(por_typo) == 1
    assert por_typo[0]["correo"] == "juan.lopez@uagrm.edu.bo"

    todos = client.get(
        "/api/v1/usuarios/buscar",
        params={"excluir_usuario_id": data_nuevo["usuario_id"]},
    ).json()
    assert len(todos) == 1

    # Correo inválido o nombre vacío debe rechazarse con HTTP 422
    assert (
        client.post(
            "/api/v1/usuarios/acceso",
            json={"correo": "correo-sin-arroba", "nombre": "Ana"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/usuarios/acceso",
            json={"correo": "ana@ejemplo.com", "nombre": "   "},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/usuarios/acceso",
            json={"correo": "' OR 1=1 --", "nombre": "Test"},
        ).status_code
        == 422
    )
