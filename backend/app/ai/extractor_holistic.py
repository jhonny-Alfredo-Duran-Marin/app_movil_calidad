"""Extractor de 138 características geométricas con MediaPipe Holistic para LSB."""

from math import atan2, dist, pi
from pathlib import Path

import cv2
import mediapipe as mp


class ExtractorHolisticLSB:
    """Extrae distancias y ángulos de manos y pose compatibles con el modelo ONNX."""

    POSE_INDICES = (11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22)
    TOTAL_FEATURES = 138

    def __init__(
        self,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
    ) -> None:
        self.min_detection_confidence = min_detection_confidence
        self.min_tracking_confidence = min_tracking_confidence

    @classmethod
    def extraer_keypoints_de_resultados(cls, results: object) -> tuple[list[float], bool]:
        """Calcula el vector de 138 features (rh, dist_rh, angulos, lh, dist_lh)."""
        left_hand = getattr(results, "left_hand_landmarks", None)
        right_hand = getattr(results, "right_hand_landmarks", None)
        pose = getattr(results, "pose_landmarks", None)

        hay_manos = bool(left_hand or right_hand)

        if left_hand:
            x_minl = min(lm.x for lm in left_hand.landmark)
            y_minl = min(lm.y for lm in left_hand.landmark)
            lh = [
                coord
                for lm in left_hand.landmark
                for coord in (lm.x - x_minl, lm.y - y_minl)
            ]
        else:
            lh = [0.0] * 42

        if right_hand:
            x_minr = min(lm.x for lm in right_hand.landmark)
            y_minr = min(lm.y for lm in right_hand.landmark)
            rh = [
                coord
                for lm in right_hand.landmark
                for coord in (lm.x - x_minr, lm.y - y_minr)
            ]
        else:
            rh = [0.0] * 42

        c_nx = pose.landmark[0].x if pose else 0.5
        c_ny = pose.landmark[0].y if pose else 0.2

        distancias_rh = (
            [dist((lm.x, lm.y), (c_nx, c_ny)) for lm in right_hand.landmark]
            if right_hand
            else [0.0] * 21
        )
        distancias_lh = (
            [dist((lm.x, lm.y), (c_nx, c_ny)) for lm in left_hand.landmark]
            if left_hand
            else [0.0] * 21
        )
        angulos = (
            [
                atan2(pose.landmark[idx].y - c_ny, pose.landmark[idx].x - c_nx)
                / (2.0 * pi)
                for idx in cls.POSE_INDICES
            ]
            if pose
            else [0.0] * 12
        )

        features = rh + distancias_rh + angulos + lh + distancias_lh
        return [float(v) for v in features], hay_manos

    def extraer_secuencia_de_video(
        self,
        video_path: Path,
        max_frames: int = 300,
    ) -> tuple[list[list[float]], list[bool], int, int]:
        """Procesa un archivo de video y devuelve secuencia, máscara de manos y conteos."""
        if not video_path.is_file():
            raise FileNotFoundError(f"Video no encontrado: {video_path}")

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError(f"No se pudo abrir el video para análisis: {video_path.name}")

        secuencia: list[list[float]] = []
        mascara_manos: list[bool] = []
        frames_totales = 0
        frames_con_manos = 0

        holistic = mp.solutions.holistic.Holistic(
            static_image_mode=False,
            min_detection_confidence=self.min_detection_confidence,
            min_tracking_confidence=self.min_tracking_confidence,
        )
        try:
            while frames_totales < max_frames:
                ret, frame = cap.read()
                if not ret:
                    break
                frames_totales += 1
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frame_rgb.flags.writeable = False
                results = holistic.process(frame_rgb)
                keypoints, hay_manos = self.extraer_keypoints_de_resultados(results)
                secuencia.append(keypoints)
                mascara_manos.append(hay_manos)
                if hay_manos:
                    frames_con_manos += 1
        finally:
            holistic.close()
            cap.release()

        return secuencia, mascara_manos, frames_totales, frames_con_manos
