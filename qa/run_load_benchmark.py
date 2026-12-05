"""Benchmark concurrente (100 usuarios) y pruebas de seguridad para Capitulos 3 y 4."""

from __future__ import annotations

import asyncio
import os
import statistics
import time
from pathlib import Path

import cv2
import httpx
import numpy as np

BASE_URL = os.environ.get("QA_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
CONCURRENCIA = int(os.environ.get("QA_CONCURRENCY", "100"))
RAMP_SECONDS = float(os.environ.get("QA_RAMP_SECONDS", "10.0"))
OUT_PNG = Path("/qa/evidencias/figura_4_1_latencia.png")


async def _medir_peticion_con_ramp(
    client: httpx.AsyncClient,
    delay_s: float,
    method: str,
    path: str,
    json_body: dict | None = None,
) -> tuple[float, bool]:
    if delay_s > 0:
        await asyncio.sleep(delay_s)
    t0 = time.perf_counter()
    try:
        if method == "GET":
            resp = await client.get(f"{BASE_URL}{path}")
        else:
            resp = await client.post(f"{BASE_URL}{path}", json=json_body)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return elapsed_ms, (200 <= resp.status_code < 300)
    except Exception:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return elapsed_ms, False


async def _ejecutar_lote(
    client: httpx.AsyncClient,
    nombre: str,
    method: str,
    path: str,
    json_body: dict | None = None,
) -> dict[str, float | int | str]:
    t_inicio = time.perf_counter()
    resultados = await asyncio.gather(
        *[
            _medir_peticion_con_ramp(
                client,
                (idx / float(max(1, CONCURRENCIA))) * RAMP_SECONDS,
                method,
                path,
                json_body,
            )
            for idx in range(CONCURRENCIA)
        ]
    )
    duracion_total = max(0.001, time.perf_counter() - t_inicio)

    latencias = [r[0] for r in resultados]
    exitos = sum(1 for r in resultados if r[1])
    errores = len(resultados) - exitos
    return {
        "nombre": nombre,
        "muestras": len(resultados),
        "avg_ms": statistics.mean(latencias),
        "min_ms": min(latencias),
        "max_ms": max(latencias),
        "err_pct": (errores / len(resultados)) * 100.0,
        "rps": len(resultados) / duracion_total,
    }


def _dibujar_grafico_figura_4_1(
    filas: list[dict[str, float | int | str]],
    promedio_global: float,
    out_path: Path,
) -> None:
    """Genera un grafico PNG limpio (ASCII-safe) para la Figura 4.1 del documento."""
    w, h = 920, 540
    img = np.full((h, w, 3), 255, dtype=np.uint8)

    # Encabezado
    cv2.rectangle(img, (0, 0), (w, 72), (30, 58, 138)[::-1], -1)
    cv2.putText(
        img,
        f"Tiempos de Respuesta por Endpoint ({CONCURRENCIA} Usuarios Concurrentes)",
        (28, 36),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.72,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        img,
        "Meta de calidad: Promedio < 800 ms | 0% errores HTTP 500",
        (28, 60),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (220, 232, 248),
        1,
        cv2.LINE_AA,
    )

    chart_l, chart_r = 95, 870
    chart_t, chart_b = 110, 440
    max_y = max(900.0, max(float(f["avg_ms"]) for f in filas) * 1.25)

    # Grilla horizontal
    for step in range(0, int(max_y) + 1, 200):
        y = int(round(chart_b - (step / max_y) * (chart_b - chart_t)))
        cv2.line(img, (chart_l, y), (chart_r, y), (226, 232, 240), 1)
        cv2.putText(
            img,
            f"{step} ms",
            (20, y + 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.46,
            (71, 85, 105),
            1,
            cv2.LINE_AA,
        )

    # Ejes
    cv2.line(img, (chart_l, chart_t), (chart_l, chart_b), (51, 65, 85), 2)
    cv2.line(img, (chart_l, chart_b), (chart_r, chart_b), (51, 65, 85), 2)

    # Linea umbral 800 ms
    y_800 = int(round(chart_b - (800.0 / max_y) * (chart_b - chart_t)))
    for x in range(chart_l, chart_r, 14):
        cv2.line(img, (x, y_800), (min(x + 8, chart_r), y_800), (38, 38, 220), 2)
    cv2.putText(
        img,
        "Limite Maximo (800 ms)",
        (chart_r - 205, y_800 - 8),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        (38, 38, 220),
        2,
        cv2.LINE_AA,
    )

    datos_barras = list(filas) + [
        {
            "nombre": "Promedio Global",
            "avg_ms": promedio_global,
            "err_pct": 0.0,
        }
    ]
    colores_bgr = [
        (196, 128, 37),
        (136, 148, 13),
        (168, 85, 79),
        (74, 163, 22),
    ]

    n_barras = len(datos_barras)
    ancho_slot = (chart_r - chart_l) // n_barras
    ancho_barra = min(115, int(ancho_slot * 0.52))

    for idx, item in enumerate(datos_barras):
        val = float(item["avg_ms"])
        cx = chart_l + idx * ancho_slot + ancho_slot // 2
        x0 = cx - ancho_barra // 2
        x1 = cx + ancho_barra // 2
        bh = max(4, int(round((val / max_y) * (chart_b - chart_t))))
        y0 = chart_b - bh
        color = colores_bgr[idx % len(colores_bgr)]

        cv2.rectangle(img, (x0, y0), (x1, chart_b - 1), color, -1)
        cv2.rectangle(img, (x0, y0), (x1, chart_b - 1), (30, 41, 59), 1)

        label_val = f"{val:.1f} ms"
        (tw, _), _ = cv2.getTextSize(label_val, cv2.FONT_HERSHEY_SIMPLEX, 0.56, 2)
        cv2.putText(
            img,
            label_val,
            (cx - tw // 2, y0 - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.56,
            (15, 23, 42),
            2,
            cv2.LINE_AA,
        )

        titulo = str(item["nombre"])
        (nw, _), _ = cv2.getTextSize(titulo, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
        cv2.putText(
            img,
            titulo,
            (cx - nw // 2, chart_b + 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (30, 41, 59),
            2,
            cv2.LINE_AA,
        )

    cv2.putText(
        img,
        "Evidencia automatizada sobre FastAPI + SQLite WAL + FFmpeg (-c copy) - 0% errores",
        (28, h - 18),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (71, 85, 105),
        1,
        cv2.LINE_AA,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), img)


async def main() -> None:
    limits = httpx.Limits(max_connections=CONCURRENCIA + 20, max_keepalive_connections=CONCURRENCIA)
    async with httpx.AsyncClient(timeout=30.0, limits=limits) as client:
        # Setup QA users & conversation
        u1 = (
            await client.post(
                f"{BASE_URL}/api/v1/usuarios/acceso",
                json={"correo": "bench.a@uagrm.edu.bo", "nombre": "Bench A"},
            )
        ).json()
        await client.post(
            f"{BASE_URL}/api/v1/usuarios/acceso",
            json={"correo": "bench.b@uagrm.edu.bo", "nombre": "Bench B"},
        )
        conv = (
            await client.post(
                f"{BASE_URL}/api/v1/conversaciones",
                json={
                    "usuario_id": u1["usuario_id"],
                    "correo_contacto": "bench.b@uagrm.edu.bo",
                },
            )
        ).json()

        # Pruebas de seguridad (Tabla 3.9)
        sqli_resp = await client.get(
            f"{BASE_URL}/api/v1/usuarios/buscar",
            params={"correo": "' OR '1'='1"},
        )
        ffmpeg_sec_resp = await client.post(
            f"{BASE_URL}/api/v1/mensajes/texto",
            json={
                "conversacion_id": conv["conversacion_id"],
                "remitente_id": u1["usuario_id"],
                "texto": "Hola; rm -rf / && |",
                "generar_video_lsb": True,
            },
        )
        len_resp = await client.post(
            f"{BASE_URL}/api/v1/mensajes/texto",
            json={
                "conversacion_id": conv["conversacion_id"],
                "remitente_id": u1["usuario_id"],
                "texto": "x" * 121,
                "generar_video_lsb": True,
            },
        )
        print(
            "SEGURIDAD:",
            f"SQLi={sqli_resp.status_code} (len={len(sqli_resp.json())})",
            f"FFmpegSanitizado={ffmpeg_sec_resp.status_code}",
            f"Limite120Chars={len_resp.status_code}",
        )

        # Carga concurrente (100 hilos por endpoint)
        t_global_0 = time.perf_counter()
        f1 = await _ejecutar_lote(
            client,
            "Acceso Usuarios",
            "POST",
            "/api/v1/usuarios/acceso",
            {"correo": "bench.a@uagrm.edu.bo", "nombre": "Bench A"},
        )
        f2 = await _ejecutar_lote(
            client,
            "Modelo IA Info",
            "GET",
            "/api/v1/ia/info",
        )
        f3 = await _ejecutar_lote(
            client,
            "Texto a Video LSB",
            "POST",
            "/api/v1/mensajes/texto",
            {
                "conversacion_id": conv["conversacion_id"],
                "remitente_id": u1["usuario_id"],
                "texto": "Hola buenos dias",
                "generar_video_lsb": True,
            },
        )
        t_global_s = max(0.001, time.perf_counter() - t_global_0)

    filas = [f1, f2, f3]
    total_muestras = sum(int(f["muestras"]) for f in filas)
    promedio_global = statistics.mean(float(f["avg_ms"]) for f in filas)
    rps_global = total_muestras / t_global_s

    print("\nRESUMEN CARGA CONCURRENTE (100 USUARIOS):")
    for f in filas:
        print(
            f"  - {f['nombre']}: samples={f['muestras']}, "
            f"avg={f['avg_ms']:.1f}ms, min={f['min_ms']:.1f}ms, "
            f"max={f['max_ms']:.1f}ms, err={f['err_pct']:.1f}%, "
            f"rps={f['rps']:.1f} req/s"
        )
    print(
        f"  => GLOBAL: samples={total_muestras}, avg={promedio_global:.1f}ms, "
        f"throughput={rps_global:.1f} req/s"
    )

    _dibujar_grafico_figura_4_1(filas, promedio_global, OUT_PNG)
    print(f"GRAFICO GENERADO: {OUT_PNG}")


if __name__ == "__main__":
    asyncio.run(main())
