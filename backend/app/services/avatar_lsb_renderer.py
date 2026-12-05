"""Renderizador de clips .mp4 animados con avatar humanoide 2D para Lengua de Señas Boliviana."""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

ANCHO = 480
ALTO = 360
FPS = 24
FRAMES_PALABRA = 30  # 1.25 s
FRAMES_LETRA = 24    # 1.00 s

# Colores en BGR para OpenCV
BGR_FONDO_TOP = (38, 22, 14)
BGR_FONDO_BOT = (22, 13, 8)
BGR_PIEL = (165, 198, 238)
BGR_PIEL_SOMBRA = (132, 165, 208)
BGR_PELO = (45, 32, 26)
BGR_OJOS = (30, 24, 20)
BGR_BOCA = (100, 108, 175)
BGR_LINEA_OSC = (26, 20, 18)
BGR_SUBTITULO_BG = (28, 18, 12)
BGR_BLANCO = (248, 250, 252)
BGR_GRIS_CLARO = (205, 213, 225)

CHAQUETAS_BGR: dict[str, tuple[int, int, int]] = {
    "CORTESIA": (184, 114, 29),   # Azul cobalto
    "PALABRA": (132, 110, 15),    # Verde azulado
    "ALFABETO": (168, 72, 67),    # Indigo
    "NUMERO": (30, 112, 194),     # Ambar oscuro
}

BADGES_BGR: dict[str, tuple[int, int, int]] = {
    "CORTESIA": (235, 165, 59),
    "PALABRA": (175, 168, 32),
    "ALFABETO": (219, 112, 108),
    "NUMERO": (60, 158, 245),
}

ETIQUETAS_CATEGORIA: dict[str, str] = {
    "CORTESIA": "CORTESIA",
    "PALABRA": "SENA LSB",
    "ALFABETO": "DELETREO",
    "NUMERO": "NUMERO",
}


@dataclass(frozen=True)
class HandPose:
    """Postura articular de una mano en coordenadas de pantalla."""

    x: float
    y: float
    ang_deg: float
    # Apertura [pulgar, indice, medio, anular, menique] en [0.0..1.0]
    dedos: tuple[float, float, float, float, float]
    palma_adelante: bool = True


@dataclass(frozen=True)
class AvatarKeyframe:
    """Fotograma clave de poses para cabeza, brazo derecho e izquierdo del avatar."""

    t: float
    der: HandPose
    izq: HandPose
    cabeza_dx: float = 0.0
    cabeza_dy: float = 0.0
    cabeza_tilt_deg: float = 0.0
    sonrisa: float = 0.35


REPOSO_DER = HandPose(178, 256, -15, (0.25, 0.25, 0.25, 0.25, 0.25))
REPOSO_IZQ = HandPose(302, 256, 15, (0.25, 0.25, 0.25, 0.25, 0.25))
F_CERRADA = (0.15, 0.12, 0.12, 0.12, 0.12)
F_ABIERTA = (0.95, 1.00, 1.00, 0.98, 0.95)
F_INDICE = (0.20, 1.00, 0.12, 0.12, 0.12)
F_VICTORIA = (0.20, 1.00, 1.00, 0.12, 0.12)
F_TRES = (0.20, 1.00, 1.00, 1.00, 0.12)
F_CUATRO = (0.18, 1.00, 1.00, 1.00, 1.00)
F_CINCO = (1.00, 1.00, 1.00, 1.00, 1.00)


def _clamp(val: float, low: float, high: float) -> float:
    return max(low, min(high, val))


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _ease_in_out(t: float) -> float:
    t = _clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _lerp_hand(a: HandPose, b: HandPose, t: float) -> HandPose:
    dedos = tuple(_lerp(da, db, t) for da, db in zip(a.dedos, b.dedos))
    return HandPose(
        x=_lerp(a.x, b.x, t),
        y=_lerp(a.y, b.y, t),
        ang_deg=_lerp(a.ang_deg, b.ang_deg, t),
        dedos=(dedos[0], dedos[1], dedos[2], dedos[3], dedos[4]),
        palma_adelante=a.palma_adelante if t < 0.5 else b.palma_adelante,
    )


def _interpolar_keyframes(keyframes: list[AvatarKeyframe], t: float) -> AvatarKeyframe:
    if t <= keyframes[0].t:
        return keyframes[0]
    if t >= keyframes[-1].t:
        return keyframes[-1]
    for idx in range(len(keyframes) - 1):
        k0 = keyframes[idx]
        k1 = keyframes[idx + 1]
        if k0.t <= t <= k1.t:
            span = max(1e-6, k1.t - k0.t)
            alpha = _ease_in_out((t - k0.t) / span)
            return AvatarKeyframe(
                t=t,
                der=_lerp_hand(k0.der, k1.der, alpha),
                izq=_lerp_hand(k0.izq, k1.izq, alpha),
                cabeza_dx=_lerp(k0.cabeza_dx, k1.cabeza_dx, alpha),
                cabeza_dy=_lerp(k0.cabeza_dy, k1.cabeza_dy, alpha),
                cabeza_tilt_deg=_lerp(k0.cabeza_tilt_deg, k1.cabeza_tilt_deg, alpha),
                sonrisa=_lerp(k0.sonrisa, k1.sonrisa, alpha),
            )
    return keyframes[-1]


def _ik_dos_huesos(
    hombro: tuple[float, float],
    muneca: tuple[float, float],
    l1: float,
    l2: float,
    doblar_izquierda: bool,
) -> tuple[tuple[int, int], tuple[int, int]]:
    """Resuelve codo en 2D mediante cinemática inversa analítica."""
    dx = muneca[0] - hombro[0]
    dy = muneca[1] - hombro[1]
    dist = math.hypot(dx, dy)
    max_reach = l1 + l2 - 2.0
    min_reach = abs(l1 - l2) + 4.0
    if dist < 1e-4:
        dx, dy, dist = 0.0, 1.0, 1.0
    clamped = _clamp(dist, min_reach, max_reach)
    ux, uy = dx / dist, dy / dist
    mx = hombro[0] + ux * clamped
    my = hombro[1] + uy * clamped

    cos_a = _clamp((l1 * l1 + clamped * clamped - l2 * l2) / (2.0 * l1 * clamped), -1.0, 1.0)
    ang = math.acos(cos_a)
    base = math.atan2(uy, ux)
    codo_ang = base + (ang if doblar_izquierda else -ang)
    cx = hombro[0] + l1 * math.cos(codo_ang)
    cy = hombro[1] + l1 * math.sin(codo_ang)
    return (int(round(cx)), int(round(cy))), (int(round(mx)), int(round(my)))


def _dibujar_texto_es(
    img: np.ndarray,
    texto: str,
    origen: tuple[int, int],
    font_scale: float,
    color: tuple[int, int, int],
    thickness: int,
) -> None:
    """Dibuja texto ASCII y reemplaza Ñ/ñ con N/n + virgulilla dibujada."""
    x_cursor, y_base = origen
    font = cv2.FONT_HERSHEY_SIMPLEX
    for ch in texto:
        es_enie = ch in ("Ñ", "ñ")
        ch_base = "N" if ch == "Ñ" else ("n" if ch == "ñ" else ch)
        (tw, th), _ = cv2.getTextSize(ch_base, font, font_scale, thickness)
        cv2.putText(
            img,
            ch_base,
            (int(round(x_cursor)), int(round(y_base))),
            font,
            font_scale,
            color,
            thickness,
            cv2.LINE_AA,
        )
        if es_enie:
            tilde_y = int(round(y_base - th - max(3, int(3 * font_scale))))
            tx0 = int(round(x_cursor + tw * 0.12))
            tx1 = int(round(x_cursor + tw * 0.5))
            tx2 = int(round(x_cursor + tw * 0.88))
            cv2.line(img, (tx0, tilde_y + 1), (tx1, tilde_y - 2), color, max(1, thickness), cv2.LINE_AA)
            cv2.line(img, (tx1, tilde_y - 2), (tx2, tilde_y + 1), color, max(1, thickness), cv2.LINE_AA)
        step = max(int(round(tw * 1.12)), int(round(8 * font_scale)))
        x_cursor += step


def _ancho_texto_es(texto: str, font_scale: float, thickness: int) -> tuple[int, int]:
    font = cv2.FONT_HERSHEY_SIMPLEX
    total_w = 0
    max_h = 0
    for ch in texto:
        ch_base = "N" if ch == "Ñ" else ("n" if ch == "ñ" else ch)
        (tw, th), _ = cv2.getTextSize(ch_base, font, font_scale, thickness)
        total_w += max(int(round(tw * 1.12)), int(round(8 * font_scale)))
        max_h = max(max_h, th)
    return total_w, max_h


def _crear_fondo_base() -> np.ndarray:
    """Genera el lienzo de estudio oscuro con degradado vertical y halo suave."""
    y_grad = np.linspace(0.0, 1.0, ALTO, dtype=np.float32)[:, None, None]
    top = np.array(BGR_FONDO_TOP, dtype=np.float32)
    bot = np.array(BGR_FONDO_BOT, dtype=np.float32)
    fondo = top * (1.0 - y_grad) + bot * y_grad
    yy, xx = np.mgrid[0:ALTO, 0:ANCHO]
    dist2 = ((xx - ANCHO * 0.5) / 210.0) ** 2 + ((yy - ALTO * 0.42) / 170.0) ** 2
    halo = np.exp(-dist2 * 1.6)[:, :, None] * 18.0
    fondo = np.clip(fondo + halo, 0, 255).astype(np.uint8)
    return fondo


def _forma_mano_alfabeto(glosa: str) -> tuple[HandPose, list[AvatarKeyframe] | None]:
    """Devuelve la postura de dedos y animación opcional para letras y números."""
    formas: dict[str, tuple[float, float, float, float, float]] = {
        "A": (0.75, 0.15, 0.15, 0.15, 0.15),
        "B": (0.20, 1.00, 1.00, 1.00, 1.00),
        "C": (0.65, 0.60, 0.60, 0.55, 0.55),
        "D": (0.45, 1.00, 0.30, 0.30, 0.30),
        "E": (0.20, 0.42, 0.42, 0.42, 0.42),
        "F": (0.45, 0.40, 1.00, 1.00, 1.00),
        "G": (0.70, 0.95, 0.15, 0.15, 0.15),
        "H": (0.30, 0.95, 0.95, 0.15, 0.15),
        "I": (0.20, 0.15, 0.15, 0.15, 1.00),
        "J": (0.20, 0.15, 0.15, 0.15, 1.00),
        "K": (0.65, 1.00, 0.90, 0.15, 0.15),
        "L": (1.00, 1.00, 0.12, 0.12, 0.12),
        "LL": (1.00, 1.00, 0.12, 0.12, 0.12),
        "M": (0.25, 0.48, 0.48, 0.48, 0.15),
        "N": (0.25, 0.48, 0.48, 0.15, 0.15),
        "Ñ": (0.25, 0.48, 0.48, 0.15, 0.15),
        "O": (0.55, 0.52, 0.52, 0.52, 0.52),
        "P": (0.65, 0.95, 0.85, 0.15, 0.15),
        "Q": (0.75, 0.85, 0.15, 0.15, 0.15),
        "R": (0.25, 1.00, 0.95, 0.15, 0.15),
        "S": (0.15, 0.15, 0.15, 0.15, 0.15),
        "T": (0.45, 0.35, 0.15, 0.15, 0.15),
        "U": (0.20, 1.00, 1.00, 0.15, 0.15),
        "V": (0.20, 1.00, 1.00, 0.15, 0.15),
        "W": (0.20, 1.00, 1.00, 1.00, 0.15),
        "X": (0.25, 0.65, 0.15, 0.15, 0.15),
        "Y": (1.00, 0.15, 0.15, 0.15, 1.00),
        "Z": (0.25, 1.00, 0.15, 0.15, 0.15),
    }

    if glosa.isdigit():
        num = int(glosa)
        mano_der_map: dict[int, tuple[float, float, float, float, float]] = {
            0: (0.55, 0.52, 0.52, 0.52, 0.52),
            1: F_INDICE,
            2: F_VICTORIA,
            3: F_TRES,
            4: F_CUATRO,
            5: F_CINCO,
        }
        if num <= 5:
            der = HandPose(166, 178, -6, mano_der_map.get(num, F_CINCO))
            return der, None
        extra = min(5, num - 5)
        der = HandPose(162, 180, -8, F_CINCO)
        izq = HandPose(318, 180, 8, mano_der_map[extra])
        kfs = [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.25, der, izq, sonrisa=0.45),
            AvatarKeyframe(0.80, der, izq, sonrisa=0.45),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ]
        return der, kfs

    dedos = formas.get(glosa, F_ABIERTA)
    ang = 75.0 if glosa in ("G", "H") else (150.0 if glosa in ("P", "Q") else -5.0)
    pose_base = HandPose(165, 176, ang, dedos)

    if glosa == "J":
        kfs = [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.25, HandPose(158, 152, -10, dedos), REPOSO_IZQ),
            AvatarKeyframe(0.55, HandPose(164, 200, -35, dedos), REPOSO_IZQ),
            AvatarKeyframe(0.80, HandPose(184, 184, -55, dedos), REPOSO_IZQ),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ]
        return pose_base, kfs
    if glosa == "Z":
        kfs = [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.22, HandPose(152, 158, 10, dedos), REPOSO_IZQ),
            AvatarKeyframe(0.45, HandPose(186, 158, -10, dedos), REPOSO_IZQ),
            AvatarKeyframe(0.68, HandPose(152, 198, 10, dedos), REPOSO_IZQ),
            AvatarKeyframe(0.85, HandPose(186, 198, -10, dedos), REPOSO_IZQ),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ]
        return pose_base, kfs
    if glosa in ("LL", "Ñ"):
        dx = 22.0 if glosa == "LL" else 14.0
        kfs = [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.24, HandPose(160 - dx * 0.5, 174, -8, dedos), REPOSO_IZQ),
            AvatarKeyframe(0.52, HandPose(160 + dx, 174, 8, dedos), REPOSO_IZQ),
            AvatarKeyframe(0.76, HandPose(160 - dx * 0.4, 174, -6, dedos), REPOSO_IZQ),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ]
        return pose_base, kfs

    return pose_base, None


def _keyframes_por_glosa(glosa: str, categoria: str) -> list[AvatarKeyframe]:
    """Devuelve la secuencia de fotogramas clave para una glosa LSB."""
    if categoria == "ALFABETO" or glosa.isdigit():
        pose_base, kfs_esp = _forma_mano_alfabeto(glosa)
        if kfs_esp is not None:
            return kfs_esp
        return [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.35),
            AvatarKeyframe(0.25, pose_base, REPOSO_IZQ, cabeza_tilt_deg=-2.0, sonrisa=0.45),
            AvatarKeyframe(0.80, pose_base, REPOSO_IZQ, cabeza_tilt_deg=-2.0, sonrisa=0.45),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.35),
        ]

    secuencias: dict[str, list[AvatarKeyframe]] = {
        "HOLA": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.5),
            AvatarKeyframe(0.22, HandPose(172, 120, -18, F_ABIERTA), REPOSO_IZQ, cabeza_tilt_deg=-4, sonrisa=0.8),
            AvatarKeyframe(0.45, HandPose(134, 114, -36, F_ABIERTA), REPOSO_IZQ, cabeza_tilt_deg=-6, sonrisa=0.9),
            AvatarKeyframe(0.68, HandPose(168, 120, -14, F_ABIERTA), REPOSO_IZQ, cabeza_tilt_deg=-3, sonrisa=0.85),
            AvatarKeyframe(0.86, HandPose(136, 115, -34, F_ABIERTA), REPOSO_IZQ, cabeza_tilt_deg=-5, sonrisa=0.85),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.5),
        ],
        "BUENOS_DIAS": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.5),
            AvatarKeyframe(0.24, HandPose(228, 152, 20, F_ABIERTA), HandPose(284, 218, 80, F_ABIERTA), sonrisa=0.75),
            AvatarKeyframe(0.55, HandPose(182, 178, -10, F_ABIERTA), HandPose(270, 214, 85, F_ABIERTA), cabeza_dy=2, sonrisa=0.85),
            AvatarKeyframe(0.82, HandPose(166, 134, -22, F_ABIERTA), HandPose(268, 214, 85, F_ABIERTA), cabeza_dy=-2, sonrisa=0.85),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.5),
        ],
        "GRACIAS": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.6),
            AvatarKeyframe(0.26, HandPose(228, 158, 15, F_ABIERTA), REPOSO_IZQ, cabeza_dy=3, sonrisa=0.85),
            AvatarKeyframe(0.68, HandPose(192, 208, -20, F_ABIERTA), REPOSO_IZQ, cabeza_dy=6, sonrisa=0.9),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.5),
        ],
        "POR_FAVOR": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.45),
            AvatarKeyframe(0.25, HandPose(228, 212, 12, F_ABIERTA), REPOSO_IZQ, cabeza_tilt_deg=3, sonrisa=0.65),
            AvatarKeyframe(0.50, HandPose(248, 206, 22, F_ABIERTA), REPOSO_IZQ, cabeza_tilt_deg=4, sonrisa=0.70),
            AvatarKeyframe(0.75, HandPose(236, 226, 8, F_ABIERTA), REPOSO_IZQ, cabeza_tilt_deg=3, sonrisa=0.65),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.45),
        ],
        "ADIOS": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.6),
            AvatarKeyframe(0.22, HandPose(142, 130, -25, F_ABIERTA), REPOSO_IZQ, sonrisa=0.75),
            AvatarKeyframe(0.42, HandPose(168, 130, 8, F_ABIERTA), REPOSO_IZQ, sonrisa=0.75),
            AvatarKeyframe(0.62, HandPose(142, 130, -25, F_ABIERTA), REPOSO_IZQ, sonrisa=0.75),
            AvatarKeyframe(0.82, HandPose(168, 130, 8, F_ABIERTA), REPOSO_IZQ, sonrisa=0.75),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.5),
        ],
        "PERDON": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.15),
            AvatarKeyframe(0.28, HandPose(232, 162, 12, F_ABIERTA), REPOSO_IZQ, cabeza_dy=4, cabeza_tilt_deg=5, sonrisa=0.10),
            AvatarKeyframe(0.55, HandPose(238, 204, 20, F_ABIERTA), REPOSO_IZQ, cabeza_dy=5, cabeza_tilt_deg=6, sonrisa=0.10),
            AvatarKeyframe(0.80, HandPose(226, 198, 10, F_ABIERTA), REPOSO_IZQ, cabeza_dy=4, sonrisa=0.15),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.25),
        ],
        "YO": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.28, HandPose(236, 208, 45, F_INDICE), REPOSO_IZQ, cabeza_dy=2, sonrisa=0.5),
            AvatarKeyframe(0.75, HandPose(238, 210, 48, F_INDICE), REPOSO_IZQ, cabeza_dy=2, sonrisa=0.5),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "MI": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.28, HandPose(234, 210, 22, F_ABIERTA), REPOSO_IZQ, cabeza_dy=2, sonrisa=0.55),
            AvatarKeyframe(0.76, HandPose(238, 212, 22, F_ABIERTA), REPOSO_IZQ, cabeza_dy=2, sonrisa=0.55),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "ES": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.26, HandPose(226, 164, 15, F_INDICE), REPOSO_IZQ),
            AvatarKeyframe(0.68, HandPose(198, 186, -10, F_INDICE), REPOSO_IZQ, cabeza_dy=3),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "NOMBRE": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.24, HandPose(214, 198, 45, F_VICTORIA), HandPose(268, 198, -45, F_VICTORIA), sonrisa=0.5),
            AvatarKeyframe(0.46, HandPose(226, 192, 40, F_VICTORIA), HandPose(254, 192, -40, F_VICTORIA), sonrisa=0.55),
            AvatarKeyframe(0.68, HandPose(216, 198, 45, F_VICTORIA), HandPose(264, 198, -45, F_VICTORIA), sonrisa=0.5),
            AvatarKeyframe(0.84, HandPose(226, 192, 40, F_VICTORIA), HandPose(254, 192, -40, F_VICTORIA), sonrisa=0.55),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "TRABAJO": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.22, HandPose(218, 206, 25, F_CERRADA), HandPose(262, 222, -25, F_CERRADA)),
            AvatarKeyframe(0.42, HandPose(230, 216, 20, F_CERRADA), HandPose(258, 222, -25, F_CERRADA)),
            AvatarKeyframe(0.62, HandPose(218, 204, 25, F_CERRADA), HandPose(262, 222, -25, F_CERRADA)),
            AvatarKeyframe(0.82, HandPose(230, 216, 20, F_CERRADA), HandPose(258, 222, -25, F_CERRADA)),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "VIVO": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.25, HandPose(210, 240, 10, F_INDICE), HandPose(270, 240, -10, F_INDICE), sonrisa=0.6),
            AvatarKeyframe(0.75, HandPose(210, 188, 10, F_INDICE), HandPose(270, 188, -10, F_INDICE), cabeza_dy=-2, sonrisa=0.7),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "SI": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.5),
            AvatarKeyframe(0.26, HandPose(178, 178, -5, F_CERRADA), REPOSO_IZQ, cabeza_dy=-2, sonrisa=0.75),
            AvatarKeyframe(0.50, HandPose(178, 204, 18, F_CERRADA), REPOSO_IZQ, cabeza_dy=6, sonrisa=0.80),
            AvatarKeyframe(0.76, HandPose(178, 182, -4, F_CERRADA), REPOSO_IZQ, cabeza_dy=0, sonrisa=0.75),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.5),
        ],
        "NO": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.15),
            AvatarKeyframe(0.25, HandPose(182, 174, -8, F_TRES), REPOSO_IZQ, cabeza_dx=-4, sonrisa=0.05),
            AvatarKeyframe(0.52, HandPose(164, 174, -18, (0.2, 0.35, 0.35, 0.12, 0.12)), REPOSO_IZQ, cabeza_dx=4, sonrisa=0.05),
            AvatarKeyframe(0.78, HandPose(182, 174, -8, F_TRES), REPOSO_IZQ, cabeza_dx=-3, sonrisa=0.1),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ, sonrisa=0.2),
        ],
        "AYUDA": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.25, HandPose(224, 212, 12, F_CERRADA), HandPose(252, 232, -65, F_ABIERTA), cabeza_dy=2),
            AvatarKeyframe(0.74, HandPose(224, 176, 8, F_CERRADA), HandPose(252, 196, -65, F_ABIERTA), cabeza_dy=-2, sonrisa=0.65),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "DOCTOR": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.26, HandPose(242, 212, 30, F_TRES), HandPose(274, 224, -45, F_ABIERTA)),
            AvatarKeyframe(0.55, HandPose(246, 220, 26, F_TRES), HandPose(274, 224, -45, F_ABIERTA), cabeza_dy=2),
            AvatarKeyframe(0.80, HandPose(242, 212, 30, F_TRES), HandPose(274, 224, -45, F_ABIERTA)),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "PROFESOR": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.26, HandPose(196, 124, -10, F_TRES), HandPose(284, 124, 10, F_TRES), sonrisa=0.55),
            AvatarKeyframe(0.74, HandPose(162, 146, -24, F_ABIERTA), HandPose(318, 146, 24, F_ABIERTA), cabeza_dy=-2, sonrisa=0.7),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "POLICIA": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.26, HandPose(208, 190, 28, (0.65, 0.60, 0.60, 0.55, 0.55)), REPOSO_IZQ),
            AvatarKeyframe(0.75, HandPose(222, 194, 34, (0.65, 0.60, 0.60, 0.55, 0.55)), REPOSO_IZQ),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "ABOGADO": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.25, HandPose(182, 186, 0, F_ABIERTA), HandPose(298, 214, 0, F_ABIERTA)),
            AvatarKeyframe(0.55, HandPose(182, 214, 0, F_ABIERTA), HandPose(298, 186, 0, F_ABIERTA)),
            AvatarKeyframe(0.82, HandPose(182, 192, 0, F_ABIERTA), HandPose(298, 208, 0, F_ABIERTA)),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "ELECTRICISTA": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.24, HandPose(204, 194, 48, F_INDICE), HandPose(276, 194, -48, F_INDICE)),
            AvatarKeyframe(0.46, HandPose(228, 194, 48, F_INDICE), HandPose(252, 194, -48, F_INDICE)),
            AvatarKeyframe(0.68, HandPose(204, 194, 48, F_INDICE), HandPose(276, 194, -48, F_INDICE)),
            AvatarKeyframe(0.84, HandPose(228, 194, 48, F_INDICE), HandPose(252, 194, -48, F_INDICE)),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "PRESIDENTE": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.24, HandPose(216, 114, 5, F_CERRADA), HandPose(264, 114, -5, F_CERRADA)),
            AvatarKeyframe(0.75, HandPose(162, 112, -20, F_ABIERTA), HandPose(318, 112, 20, F_ABIERTA), cabeza_dy=-2, sonrisa=0.65),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "LA_PAZ": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.24, HandPose(202, 174, -10, F_VICTORIA), HandPose(278, 202, 20, F_ABIERTA), sonrisa=0.6),
            AvatarKeyframe(0.55, HandPose(232, 202, 12, F_ABIERTA), HandPose(252, 202, -12, F_ABIERTA), sonrisa=0.7),
            AvatarKeyframe(0.82, HandPose(182, 214, -22, F_ABIERTA), HandPose(298, 214, 22, F_ABIERTA), sonrisa=0.7),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "SUCRE": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.24, HandPose(176, 186, -10, F_TRES), REPOSO_IZQ, sonrisa=0.55),
            AvatarKeyframe(0.54, HandPose(220, 152, 0, F_ABIERTA), HandPose(260, 152, 0, F_ABIERTA), sonrisa=0.65),
            AvatarKeyframe(0.82, HandPose(178, 198, -18, F_ABIERTA), HandPose(302, 198, 18, F_ABIERTA), sonrisa=0.65),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
        "COCHABAMBA": [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.24, HandPose(188, 176, 0, (0.65, 0.60, 0.60, 0.55, 0.55)), REPOSO_IZQ, sonrisa=0.55),
            AvatarKeyframe(0.54, HandPose(208, 212, 10, F_ABIERTA), HandPose(272, 212, -10, F_ABIERTA), sonrisa=0.65),
            AvatarKeyframe(0.82, HandPose(162, 182, -22, F_ABIERTA), HandPose(318, 182, 22, F_ABIERTA), sonrisa=0.7),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
    }
    return secuencias.get(
        glosa,
        [
            AvatarKeyframe(0.0, REPOSO_DER, REPOSO_IZQ),
            AvatarKeyframe(0.30, HandPose(184, 180, -15, F_ABIERTA), HandPose(296, 180, 15, F_ABIERTA), sonrisa=0.5),
            AvatarKeyframe(0.75, HandPose(184, 180, -15, F_ABIERTA), HandPose(296, 180, 15, F_ABIERTA), sonrisa=0.5),
            AvatarKeyframe(1.0, REPOSO_DER, REPOSO_IZQ),
        ],
    )


def _dibujar_mano(img: np.ndarray, pose: HandPose, es_derecha: bool) -> None:
    """Dibuja una mano articulada con palma y 5 dedos según rotación y apertura."""
    ang = math.radians(pose.ang_deg)
    # Vector eje vertical de la mano (hacia arriba de los dedos cuando ang=0)
    ux = math.sin(ang)
    uy = -math.cos(ang)
    # Vector perpendicular (hacia el pulgar si es mano derecha vista de frente)
    px = math.cos(ang) * (1.0 if es_derecha else -1.0)
    py = math.sin(ang) * (1.0 if es_derecha else -1.0)

    cx, cy = pose.x, pose.y
    palm_r = 12
    # Sombra ligera + palma ovalada
    palma_ctr = (int(round(cx)), int(round(cy)))
    cv2.ellipse(
        img,
        palma_ctr,
        (palm_r, 14),
        pose.ang_deg,
        0,
        360,
        BGR_PIEL_SOMBRA if not pose.palma_adelante else BGR_PIEL,
        -1,
        cv2.LINE_AA,
    )
    cv2.ellipse(
        img,
        palma_ctr,
        (palm_r, 14),
        pose.ang_deg,
        0,
        360,
        BGR_LINEA_OSC,
        1,
        cv2.LINE_AA,
    )

    # Pulgar
    open_t = pose.dedos[0]
    t_base = (cx + px * 9.0 - ux * 2.0, cy + py * 9.0 - uy * 2.0)
    t_len = 8.0 + 11.0 * open_t
    t_dir_x = px * (0.75 if open_t > 0.45 else 0.15) + ux * 0.65
    t_dir_y = py * (0.75 if open_t > 0.45 else 0.15) + uy * 0.65
    t_tip = (t_base[0] + t_dir_x * t_len, t_base[1] + t_dir_y * t_len)
    cv2.line(
        img,
        (int(round(t_base[0])), int(round(t_base[1]))),
        (int(round(t_tip[0])), int(round(t_tip[1]))),
        BGR_PIEL,
        5,
        cv2.LINE_AA,
    )
    cv2.circle(img, (int(round(t_tip[0])), int(round(t_tip[1]))), 2, BGR_LINEA_OSC, 1, cv2.LINE_AA)

    # 4 dedos (indice, medio, anular, menique)
    offsets_lat = (7.5, 2.5, -2.5, -7.5)
    longitudes_max = (21.0, 24.0, 21.5, 17.0)
    abanico = (0.14, 0.04, -0.05, -0.15)
    for idx in range(4):
        apertura = pose.dedos[idx + 1]
        bx = cx + px * offsets_lat[idx] + ux * 10.0
        by = cy + py * offsets_lat[idx] + uy * 10.0
        largo = 3.5 + longitudes_max[idx] * apertura
        dir_x = ux + px * abanico[idx] * apertura
        dir_y = uy + py * abanico[idx] * apertura
        tip_x = bx + dir_x * largo
        tip_y = by + dir_y * largo
        cv2.line(
            img,
            (int(round(bx)), int(round(by))),
            (int(round(tip_x)), int(round(tip_y))),
            BGR_PIEL,
            4,
            cv2.LINE_AA,
        )
        cv2.circle(img, (int(round(tip_x)), int(round(tip_y))), 2, BGR_PIEL_SOMBRA, -1, cv2.LINE_AA)


def _dibujar_frame_avatar(
    fondo_base: np.ndarray,
    kf: AvatarKeyframe,
    glosa: str,
    categoria: str,
    progreso: float,
) -> np.ndarray:
    """Dibuja un fotograma completo del avatar humanoide 2D y la interfaz inferior."""
    img = fondo_base.copy()
    cat_key = "NUMERO" if glosa.isdigit() else categoria
    chaqueta = CHAQUETAS_BGR.get(cat_key, CHAQUETAS_BGR["PALABRA"])
    acento = BADGES_BGR.get(cat_key, BADGES_BGR["PALABRA"])

    cx = 240 + kf.cabeza_dx
    cy = 112 + kf.cabeza_dy

    # 1. Torso y hombros
    torso_pts = np.array(
        [
            [184, 302],
            [176, 206],
            [202, 184],
            [278, 184],
            [304, 206],
            [296, 302],
        ],
        dtype=np.int32,
    )
    cv2.fillConvexPoly(img, torso_pts, chaqueta, cv2.LINE_AA)
    cv2.polylines(img, [torso_pts], True, BGR_LINEA_OSC, 2, cv2.LINE_AA)

    # Cuello de camiseta interior + cuello humano
    cv2.fillConvexPoly(
        img,
        np.array([[220, 184], [260, 184], [240, 212]], dtype=np.int32),
        BGR_BLANCO,
        cv2.LINE_AA,
    )
    cv2.rectangle(img, (228, 152), (252, 188), BGR_PIEL_SOMBRA, -1, cv2.LINE_AA)

    # 2. Cabeza, cabello, ojos y expresión
    cabeza_ctr = (int(round(cx)), int(round(cy)))
    # Cabello trasero y superior
    cv2.ellipse(img, (cabeza_ctr[0], cabeza_ctr[1] - 6), (34, 40), kf.cabeza_tilt_deg, 0, 360, BGR_PELO, -1, cv2.LINE_AA)
    # Orejas
    cv2.circle(img, (cabeza_ctr[0] - 30, cabeza_ctr[1] + 4), 7, BGR_PIEL_SOMBRA, -1, cv2.LINE_AA)
    cv2.circle(img, (cabeza_ctr[0] + 30, cabeza_ctr[1] + 4), 7, BGR_PIEL_SOMBRA, -1, cv2.LINE_AA)
    # Rostro
    cv2.ellipse(img, cabeza_ctr, (29, 36), kf.cabeza_tilt_deg, 0, 360, BGR_PIEL, -1, cv2.LINE_AA)
    cv2.ellipse(img, cabeza_ctr, (29, 36), kf.cabeza_tilt_deg, 0, 360, BGR_LINEA_OSC, 1, cv2.LINE_AA)
    # Flequillo superior
    cv2.ellipse(img, (cabeza_ctr[0], cabeza_ctr[1] - 20), (28, 16), kf.cabeza_tilt_deg, 180, 360, BGR_PELO, -1, cv2.LINE_AA)

    # Parpadeo natural hacia la mitad del clip
    parpadeo = 0.45 <= progreso <= 0.53
    for ojo_dx in (-11, 11):
        ox = int(round(cx + ojo_dx))
        oy = int(round(cy - 3))
        cv2.line(img, (ox - 6, oy - 8), (ox + 6, oy - 9), BGR_PELO, 2, cv2.LINE_AA)
        if parpadeo:
            cv2.line(img, (ox - 4, oy), (ox + 4, oy), BGR_OJOS, 2, cv2.LINE_AA)
        else:
            cv2.circle(img, (ox, oy), 3, BGR_OJOS, -1, cv2.LINE_AA)
            cv2.circle(img, (ox + 1, oy - 1), 1, BGR_BLANCO, -1, cv2.LINE_AA)

    # Nariz sutil y boca expresiva
    cv2.line(img, (cabeza_ctr[0], cabeza_ctr[1] + 2), (cabeza_ctr[0] - 2, cabeza_ctr[1] + 10), BGR_PIEL_SOMBRA, 2, cv2.LINE_AA)
    boca_y = cabeza_ctr[1] + 18
    if kf.sonrisa >= 0.35:
        cv2.ellipse(img, (cabeza_ctr[0], boca_y - 2), (9, int(round(4 + 3 * kf.sonrisa))), 0, 15, 165, BGR_BOCA, 2, cv2.LINE_AA)
    else:
        cv2.line(img, (cabeza_ctr[0] - 7, boca_y + 1), (cabeza_ctr[0] + 7, boca_y + 1), BGR_BOCA, 2, cv2.LINE_AA)

    # 3. Brazos con cinemática inversa (2 huesos) y manos articuladas
    hombro_der = (186.0, 198.0)
    hombro_izq = (294.0, 198.0)

    codo_der, muneca_der = _ik_dos_huesos(hombro_der, (kf.der.x, kf.der.y), 58.0, 56.0, doblar_izquierda=True)
    codo_izq, muneca_izq = _ik_dos_huesos(hombro_izq, (kf.izq.x, kf.izq.y), 58.0, 56.0, doblar_izquierda=False)

    for (h_pt, c_pt, m_pt) in (
        ((int(round(hombro_der[0])), int(round(hombro_der[1]))), codo_der, muneca_der),
        ((int(round(hombro_izq[0])), int(round(hombro_izq[1]))), codo_izq, muneca_izq),
    ):
        cv2.line(img, h_pt, c_pt, chaqueta, 16, cv2.LINE_AA)
        cv2.line(img, c_pt, m_pt, chaqueta, 13, cv2.LINE_AA)
        cv2.circle(img, c_pt, 7, chaqueta, -1, cv2.LINE_AA)
        cv2.circle(img, m_pt, 5, BGR_PIEL_SOMBRA, -1, cv2.LINE_AA)

    _dibujar_mano(img, HandPose(muneca_izq[0], muneca_izq[1], kf.izq.ang_deg, kf.izq.dedos, kf.izq.palma_adelante), es_derecha=False)
    _dibujar_mano(img, HandPose(muneca_der[0], muneca_der[1], kf.der.ang_deg, kf.der.dedos, kf.der.palma_adelante), es_derecha=True)

    # 4. Insignia superior izquierda de categoría
    etiqueta_cat = ETIQUETAS_CATEGORIA.get(cat_key, "SENA LSB")
    pill_w = 104 if len(etiqueta_cat) <= 8 else 118
    cv2.rectangle(img, (16, 14), (16 + pill_w, 40), acento, -1, cv2.LINE_AA)
    cv2.putText(img, etiqueta_cat, (26, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (15, 23, 42), 2, cv2.LINE_AA)

    # 5. Medallón superior derecho para deletreo / números
    if categoria == "ALFABETO" or glosa.isdigit():
        cv2.circle(img, (ANCHO - 44, 42), 24, (45, 34, 24), -1, cv2.LINE_AA)
        cv2.circle(img, (ANCHO - 44, 42), 24, acento, 2, cv2.LINE_AA)
        tw, th = _ancho_texto_es(glosa, 0.80, 2)
        _dibujar_texto_es(img, glosa, (ANCHO - 44 - tw // 2, 42 + th // 2), 0.80, BGR_BLANCO, 2)

    # 6. Barra inferior de subtítulo LSB + barra de progreso
    cv2.rectangle(img, (0, ALTO - 60), (ANCHO, ALTO), BGR_SUBTITULO_BG, -1)
    cv2.line(img, (0, ALTO - 60), (ANCHO, ALTO - 60), acento, 2)

    texto_glosa = glosa.replace("_", " ")
    escala = 0.78 if len(texto_glosa) <= 12 else 0.62
    tw, _ = _ancho_texto_es(texto_glosa, escala, 2)
    tx = max(16, (ANCHO - tw) // 2)
    _dibujar_texto_es(img, texto_glosa, (tx, ALTO - 24), escala, BGR_BLANCO, 2)

    # Barra de progreso sutil en el borde inferior
    prog_w = int(round(ANCHO * _clamp(progreso, 0.0, 1.0)))
    cv2.rectangle(img, (0, ALTO - 5), (prog_w, ALTO), acento, -1)

    return img


def renderizar_clip_avatar_lsb(destino: Path, glosa: str, categoria: str) -> float:
    """Genera un clip .mp4 animado (480x360, 24fps, H.264) para una glosa LSB y retorna su duración."""
    es_corto = categoria == "ALFABETO" or glosa.isdigit()
    total_frames = FRAMES_LETRA if es_corto else FRAMES_PALABRA
    duracion_seg = total_frames / float(FPS)

    fondo_base = _crear_fondo_base()
    keyframes = _keyframes_por_glosa(glosa, categoria)

    buffer_frames = bytearray()
    for frame_idx in range(total_frames):
        progreso = frame_idx / float(max(1, total_frames - 1))
        kf = _interpolar_keyframes(keyframes, progreso)
        frame = _dibujar_frame_avatar(fondo_base, kf, glosa, categoria, progreso)
        buffer_frames.extend(np.ascontiguousarray(frame).tobytes())

    destino.parent.mkdir(parents=True, exist_ok=True)
    comando = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{ANCHO}x{ALTO}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-video_track_timescale",
        "24000",
        "-movflags",
        "+faststart",
        "-an",
        str(destino),
    ]
    resultado = subprocess.run(
        comando,
        input=bytes(buffer_frames),
        capture_output=True,
        check=False,
    )
    if resultado.returncode != 0 or not destino.is_file():
        stderr_txt = resultado.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(
            f"No se pudo renderizar el clip avatar {destino.name}: {stderr_txt}"
        )

    return duracion_seg
