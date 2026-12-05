"""Pruebas de integración y unitarias del modelo ONNX LSB y MediaPipe Holistic."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

from app.ai.clases_lsb import SIGNOS_LSB
from app.ai.extractor_holistic import ExtractorHolisticLSB
from app.ai.traductor_onnx import SignoDetectado, TraductorOnnxLSB
from app.config import Settings


def _fake_holistic_results() -> SimpleNamespace:
    """Construye landmarks sintéticos compatibles con ExtractorHolisticLSB."""
    hand = SimpleNamespace(
        landmark=[
            SimpleNamespace(x=0.1 + i * 0.01, y=0.2 + i * 0.01)
            for i in range(21)
        ]
    )
    pose = SimpleNamespace(
        landmark=[
            SimpleNamespace(x=0.5 + i * 0.005, y=0.2 + i * 0.005)
            for i in range(25)
        ]
    )
    return SimpleNamespace(
        left_hand_landmarks=hand,
        right_hand_landmarks=hand,
        pose_landmarks=pose,
    )


def test_info_ia_e_inferencia_onnx(
    client: TestClient,
    test_settings: Settings,
) -> None:
    """Verifica metadatos /api/v1/ia/info e inferencia directa ONNX (30x138)."""
    resp_info = client.get("/api/v1/ia/info")
    assert resp_info.status_code == 200
    info = resp_info.json()
    assert info["modelo_cargado"] is True
    assert info["total_clases"] == 58
    assert info["ventana_frames"] == 30
    assert info["features_por_frame"] == 138
    assert "HOLA" in info["clases"]

    traductor = TraductorOnnxLSB(test_settings.model_path)
    signo, confianza = traductor.predecir_ventana(
        np.zeros((30, 138), dtype=np.float32)
    )
    assert signo in SIGNOS_LSB.values()
    assert 0.0 <= confianza <= 1.0


def test_extractor_ventanas_y_ensamblaje_texto(test_settings: Settings) -> None:
    """Valida extracción de 138 features, ventanas 30/60+ y ensamblaje de glosas."""
    features, hay_manos = ExtractorHolisticLSB.extraer_keypoints_de_resultados(
        _fake_holistic_results()
    )
    assert hay_manos is True
    assert len(features) == 138

    ventanas_cortas = TraductorOnnxLSB._construir_ventanas(
        [features] * 12,
        [True] * 12,
    )
    assert len(ventanas_cortas) == 1
    assert ventanas_cortas[0].shape == (30, 138)

    ventanas_largas = TraductorOnnxLSB._construir_ventanas(
        [features] * 65,
        [True] * 65,
    )
    assert len(ventanas_largas) == 2

    texto = TraductorOnnxLSB._ensamblar_texto(
        [
            SignoDetectado("HOLA", 0.91),
            SignoDetectado("HOLA", 0.89),
            SignoDetectado(" ", 0.85),
            SignoDetectado("A", 0.90),
            SignoDetectado("N", 0.88),
            SignoDetectado("A", 0.92),
        ]
    )
    assert texto == "HOLA ANA"

    traductor = TraductorOnnxLSB(test_settings.model_path)
    fake_video = test_settings.clips_dir / "palabra_hola.mp4"
    with (
        patch.object(
            traductor.extractor,
            "extraer_secuencia_de_video",
            return_value=([features] * 35, [True] * 35, 35, 35),
        ),
        patch.object(
            traductor,
            "predecir_ventana",
            return_value=("HOLA", 0.94),
        ),
    ):
        resultado = traductor.traducir_video(fake_video, umbral=0.50)
    assert resultado.manos_detectadas is True
    assert resultado.texto == "HOLA"
    assert resultado.confianza == 0.94


def test_traducir_video_ia_y_mensaje_video_automatico(
    client: TestClient,
    test_settings: Settings,
) -> None:
    """Valida POST /api/v1/ia/traducir-video y POST /api/v1/mensajes/video sin texto."""
    clip_bytes = Path(test_settings.clips_dir / "palabra_hola.mp4").read_bytes()

    resp_ia = client.post(
        "/api/v1/ia/traducir-video",
        files={"video": ("hola.mp4", clip_bytes, "video/mp4")},
    )
    assert resp_ia.status_code == 200
    data_ia = resp_ia.json()
    assert data_ia["frames_totales"] > 0
    assert data_ia["modelo"] == "model_transformer_enco_v4.onnx"
    assert data_ia["manos_detectadas"] is False

    # Archivo vacío debe retornar HTTP 422
    resp_vacio = client.post(
        "/api/v1/ia/traducir-video",
        files={"video": ("vacio.mp4", b"", "video/mp4")},
    )
    assert resp_vacio.status_code == 422

    # Flujo completo de chat enviando video con texto_opcional vacío -> llama a la IA
    ana = client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "ana.ia@uagrm.edu.bo", "nombre": "Ana"},
    ).json()
    client.post(
        "/api/v1/usuarios/acceso",
        json={"correo": "juan.ia@uagrm.edu.bo", "nombre": "Juan"},
    )
    conv_id = client.post(
        "/api/v1/conversaciones",
        json={
            "usuario_id": ana["usuario_id"],
            "correo_contacto": "juan.ia@uagrm.edu.bo",
        },
    ).json()["conversacion_id"]

    resp_msg = client.post(
        "/api/v1/mensajes/video",
        data={
            "conversacion_id": str(conv_id),
            "remitente_id": str(ana["usuario_id"]),
            "texto_opcional": "",
        },
        files={"video": ("sena.mp4", clip_bytes, "video/mp4")},
    )
    assert resp_msg.status_code == 200
    msg = resp_msg.json()
    assert msg["tipo_origen"] == "VIDEO_SENA"
    assert msg["url_video"].startswith("/static/videos_generados/")
    assert "no se detectaron manos" in msg["contenido_texto"].lower()
