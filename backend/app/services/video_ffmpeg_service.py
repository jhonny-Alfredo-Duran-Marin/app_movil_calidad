"""Servicio de concatenación rápida y normalización de videos mediante FFmpeg."""

import hashlib
import os
import subprocess
import time
from pathlib import Path
from uuid import uuid4


class VideoFFmpegService:
    """Ensambla secuencias de clips LSB y normaliza videos grabados por usuarios."""

    EXTENSIONES_PERMITIDAS = {".mp4", ".webm", ".mov", ".mkv"}
    MAX_VIDEO_BYTES = 25 * 1024 * 1024

    def concatenar(
        self,
        rutas_clips: list[str],
        output_dir: Path,
        clips_dir: Path | None = None,
    ) -> tuple[str, int]:
        """Concatena los clips indicados y retorna (nombre_archivo, tiempo_ms)."""
        if not rutas_clips:
            raise ValueError("La lista de clips para concatenar no puede estar vacía.")

        base_dir = clips_dir.resolve() if clips_dir is not None else None
        resolved_clips: list[Path] = []
        for ruta in rutas_clips:
            clip_path = Path(ruta).resolve()
            if base_dir is not None and not clip_path.is_relative_to(base_dir):
                raise ValueError(f"Ruta de clip fuera del directorio permitido: {ruta}")
            if not clip_path.is_file():
                raise FileNotFoundError(f"Clip LSB no encontrado: {clip_path}")
            resolved_clips.append(clip_path)

        output_dir.mkdir(parents=True, exist_ok=True)
        unique_id = uuid4().hex
        concat_list_path = output_dir / f"concat_{unique_id}.txt"
        tmp_output_path = output_dir / f"tmp_{unique_id}.mp4"

        hasher = hashlib.sha1()
        for clip in resolved_clips:
            stat = clip.stat()
            hasher.update(
                f"{clip.as_posix()}:{stat.st_size}:{stat.st_mtime_ns}|".encode("utf-8")
            )
        output_filename = f"lsb_{hasher.hexdigest()[:16]}.mp4"
        output_path = output_dir / output_filename

        inicio = time.perf_counter()
        if output_path.is_file() and output_path.stat().st_size > 0:
            elapsed_ms = max(1, int((time.perf_counter() - inicio) * 1000))
            return output_filename, elapsed_ms

        try:
            with concat_list_path.open("w", encoding="utf-8") as fh:
                for clip in resolved_clips:
                    escaped = clip.as_posix().replace("'", r"'\''")
                    fh.write(f"file '{escaped}'\n")

            comando = [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list_path),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(tmp_output_path),
            ]
            resultado = subprocess.run(
                comando,
                capture_output=True,
                text=True,
                check=False,
            )
            if resultado.returncode != 0 or not tmp_output_path.is_file():
                raise RuntimeError(
                    f"Error al ensamblar video con FFmpeg: {resultado.stderr.strip()}"
                )
            os.replace(tmp_output_path, output_path)
        finally:
            if concat_list_path.exists():
                concat_list_path.unlink(missing_ok=True)
            if tmp_output_path.exists():
                tmp_output_path.unlink(missing_ok=True)

        elapsed_ms = max(1, int((time.perf_counter() - inicio) * 1000))
        return output_filename, elapsed_ms

    def guardar_y_normalizar_video(
        self,
        contenido_bytes: bytes,
        extension_original: str,
        output_dir: Path,
    ) -> str:
        """Guarda un video grabado por el usuario y lo convierte a MP4 compatible."""
        if not contenido_bytes:
            raise ValueError("El archivo de video está vacío.")
        if len(contenido_bytes) > self.MAX_VIDEO_BYTES:
            raise ValueError("El video supera el tamaño máximo permitido de 25 MB.")

        ext = extension_original.strip().lower()
        if ext and not ext.startswith("."):
            ext = f".{ext}"
        if not ext:
            ext = ".mp4"
        if ext not in self.EXTENSIONES_PERMITIDAS:
            raise ValueError(
                f"Formato de video no soportado ({ext}). Use MP4, WEBM, MOV o MKV."
            )

        output_dir.mkdir(parents=True, exist_ok=True)
        unique_id = uuid4().hex
        output_filename = f"sena_{unique_id}.mp4"
        output_path = output_dir / output_filename

        if ext == ".mp4":
            output_path.write_bytes(contenido_bytes)
            return output_filename

        temp_input = output_dir / f"tmp_{unique_id}{ext}"
        try:
            temp_input.write_bytes(contenido_bytes)
            comando = [
                "ffmpeg",
                "-y",
                "-i",
                str(temp_input),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "-an",
                str(output_path),
            ]
            resultado = subprocess.run(
                comando,
                capture_output=True,
                text=True,
                check=False,
            )
            if resultado.returncode != 0 or not output_path.is_file():
                raise RuntimeError(
                    f"Error al convertir video con FFmpeg: {resultado.stderr.strip()}"
                )
        finally:
            if temp_input.exists():
                temp_input.unlink(missing_ok=True)

        return output_filename
