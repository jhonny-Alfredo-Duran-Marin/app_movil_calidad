"""Inferencia de Lengua de Señas Boliviana (LSB) con Transformer Encoder ONNX."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import time

import numpy as np
import onnxruntime as ort

from app.ai.clases_lsb import SIGNOS_LSB
from app.ai.extractor_holistic import ExtractorHolisticLSB


@dataclass(frozen=True)
class SignoDetectado:
    """Signo individual detectado en una ventana de 30 fotogramas."""

    texto: str
    confianza: float


@dataclass(frozen=True)
class ResultadoTraduccionVideo:
    """Resultado consolidado de inferencia sobre un archivo de video."""

    texto: str | None
    confianza: float
    signos_detectados: list[SignoDetectado]
    manos_detectadas: bool
    frames_totales: int
    frames_con_manos: int
    tiempo_inferencia_ms: int
    modelo: str


class TraductorOnnxLSB:
    """Ejecuta el pipeline MediaPipe Holistic -> ONNX Transformer Encoder (58 clases)."""

    VENTANA_FRAMES = 30
    FEATURES_POR_FRAME = 138

    def __init__(self, model_path: Path) -> None:
        self.model_path = Path(model_path)
        if not self.model_path.is_file():
            raise FileNotFoundError(
                f"Modelo ONNX de LSB no encontrado en {self.model_path}"
            )
        self.session = ort.InferenceSession(
            str(self.model_path),
            providers=["CPUExecutionProvider"],
        )
        self.input_name = self.session.get_inputs()[0].name
        self.extractor = ExtractorHolisticLSB()

    def predecir_ventana(self, secuencia_30x138: np.ndarray) -> tuple[str, float]:
        """Predice clase y confianza sobre una ventana de forma (30, 138)."""
        arr = np.asarray(secuencia_30x138, dtype=np.float32)
        if arr.shape != (self.VENTANA_FRAMES, self.FEATURES_POR_FRAME):
            raise ValueError(
                f"Se esperaba forma ({self.VENTANA_FRAMES}, {self.FEATURES_POR_FRAME}), "
                f"se recibió {arr.shape}."
            )
        batch = np.expand_dims(arr, axis=0)
        logits = self.session.run(None, {self.input_name: batch})[0]
        shifted = logits - np.max(logits, axis=1, keepdims=True)
        exp_vector = np.exp(shifted)
        probabilidades = exp_vector / np.sum(exp_vector, axis=1, keepdims=True)
        idx = int(np.argmax(probabilidades[0]))
        confianza = float(probabilidades[0, idx])
        signo = SIGNOS_LSB.get(idx, "")
        return signo, round(confianza, 4)

    @classmethod
    def _construir_ventanas(
        cls,
        secuencia: list[list[float]],
        mascara_manos: list[bool],
    ) -> list[np.ndarray]:
        """Construye una o más ventanas de 30x138 enfocadas en fotogramas con manos."""
        if not secuencia:
            return []

        frames_activos = [
            frame for frame, activo in zip(secuencia, mascara_manos) if activo
        ]
        base = frames_activos if len(frames_activos) >= 5 else secuencia

        if len(base) < 60:
            indices = np.linspace(0, len(base) - 1, cls.VENTANA_FRAMES).round().astype(int)
            ventana = np.asarray([base[i] for i in indices], dtype=np.float32)
            return [ventana]

        ventanas: list[np.ndarray] = []
        for inicio in range(0, len(base) - cls.VENTANA_FRAMES + 1, cls.VENTANA_FRAMES):
            sub = base[inicio : inicio + cls.VENTANA_FRAMES]
            ventanas.append(np.asarray(sub, dtype=np.float32))
        return ventanas

    @staticmethod
    def _ensamblar_texto(signos: list[SignoDetectado]) -> str | None:
        """Combina signos detectados eliminando repeticiones consecutivas."""
        if not signos:
            return None

        filtrados: list[str] = []
        for item in signos:
            token = item.texto
            if not filtrados or filtrados[-1] != token:
                filtrados.append(token)

        partes: list[str] = []
        buffer_letras: list[str] = []

        for token in filtrados:
            if token == " ":
                if buffer_letras:
                    partes.append("".join(buffer_letras))
                    buffer_letras.clear()
                continue
            if len(token) == 1 or token == "LL":
                buffer_letras.append(token)
            else:
                if buffer_letras:
                    partes.append("".join(buffer_letras))
                    buffer_letras.clear()
                partes.append(token)

        if buffer_letras:
            partes.append("".join(buffer_letras))

        resultado = " ".join(p for p in partes if p).strip()
        return resultado or None

    def traducir_video(
        self,
        video_path: Path,
        umbral: float = 0.50,
    ) -> ResultadoTraduccionVideo:
        """Extrae secuencia de video y ejecuta inferencia ONNX ventana por ventana."""
        inicio = time.perf_counter()
        secuencia, mascara_manos, frames_totales, frames_con_manos = (
            self.extractor.extraer_secuencia_de_video(video_path)
        )
        manos_detectadas = frames_con_manos > 0

        if not secuencia or not manos_detectadas:
            elapsed = max(1, int((time.perf_counter() - inicio) * 1000))
            return ResultadoTraduccionVideo(
                texto=None,
                confianza=0.0,
                signos_detectados=[],
                manos_detectadas=False,
                frames_totales=frames_totales,
                frames_con_manos=frames_con_manos,
                tiempo_inferencia_ms=elapsed,
                modelo=self.model_path.name,
            )

        ventanas = self._construir_ventanas(secuencia, mascara_manos)
        detectados: list[SignoDetectado] = []
        mejor_confianza = 0.0

        for ventana in ventanas:
            signo, conf = self.predecir_ventana(ventana)
            if conf > mejor_confianza:
                mejor_confianza = conf
            if conf >= umbral and signo:
                detectados.append(SignoDetectado(texto=signo, confianza=conf))

        texto_final = self._ensamblar_texto(detectados)
        confianza_promedio = (
            round(sum(s.confianza for s in detectados) / len(detectados), 4)
            if detectados
            else round(mejor_confianza, 4)
        )
        elapsed = max(1, int((time.perf_counter() - inicio) * 1000))

        return ResultadoTraduccionVideo(
            texto=texto_final,
            confianza=confianza_promedio,
            signos_detectados=detectados,
            manos_detectadas=True,
            frames_totales=frames_totales,
            frames_con_manos=frames_con_manos,
            tiempo_inferencia_ms=elapsed,
            modelo=self.model_path.name,
        )


@lru_cache(maxsize=2)
def get_traductor_onnx(model_path_str: str) -> TraductorOnnxLSB:
    """Devuelve una instancia cacheada del traductor ONNX para reutilizar la sesión."""
    return TraductorOnnxLSB(Path(model_path_str))
