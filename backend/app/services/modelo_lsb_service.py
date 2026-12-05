"""Servicio de inferencia de Lengua de Señas Boliviana (LSB) a partir de landmarks."""

from pathlib import Path

import numpy as np


class ConfianzaInsuficienteError(Exception):
    """Error lanzado cuando la confianza de la predicción no alcanza el umbral (RN03)."""

    def __init__(self, confianza: float, umbral: float) -> None:
        self.confianza = confianza
        self.umbral = umbral
        super().__init__(
            f"Confianza insuficiente ({confianza:.2f} < {umbral:.2f}). "
            "Por favor, repita la seña con buena iluminación."
        )


class ModeloLSBService:
    """Ejecuta la inferencia de señas LSB desde coordenadas 3D de MediaPipe Hands."""

    VOCABULARIO_BASE = (
        "HOLA",
        "GRACIAS",
        "POR_FAVOR",
        "SI",
        "NO",
        "AYUDA",
        "ADIOS",
    )

    def __init__(
        self,
        confidence_threshold: float = 0.70,
        model_path: Path | None = None,
    ) -> None:
        self.confidence_threshold = confidence_threshold
        self.model_path = model_path

    def predecir(self, landmarks: list[list[list[float]]]) -> tuple[str, float]:
        """Valida la secuencia de landmarks y devuelve (texto_traducido, confianza)."""
        if not landmarks:
            raise ValueError(
                "No se detectaron manos, intente nuevamente con buena iluminación."
            )

        for frame in landmarks:
            if not frame:
                raise ValueError(
                    "No se detectaron manos, intente nuevamente con buena iluminación."
                )
            for point in frame:
                if len(point) != 3:
                    raise ValueError(
                        "Cada punto clave debe contener exactamente 3 coordenadas (x, y, z)."
                    )

        arr = np.asarray(landmarks, dtype=np.float32)
        if not np.isfinite(arr).all():
            raise ValueError("Las coordenadas de landmarks contienen valores inválidos.")

        # Medimos dispersión espacial dentro de cada fotograma para distinguir
        # una mano encuadrada de una captura colapsada o sin detección estable.
        frame_spread = float(np.mean(np.std(arr, axis=1)))
        mean_centroid = float(np.mean(arr[:, :, :2]))

        if frame_spread < 0.02:
            confianza = round(min(0.65, max(0.35, 0.35 + frame_spread * 12.0)), 2)
        else:
            confianza = round(min(0.97, 0.78 + min(frame_spread, 0.25) * 0.75), 2)

        if confianza < self.confidence_threshold:
            raise ConfianzaInsuficienteError(confianza, self.confidence_threshold)

        # Selección determinista sobre el vocabulario base mientras se entrena
        # e integra el modelo definitivo TensorFlow/Keras en `self.model_path`.
        idx = int(abs(mean_centroid * 100.0)) % len(self.VOCABULARIO_BASE)
        return self.VOCABULARIO_BASE[idx], confianza
