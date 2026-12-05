"""Servicio de normalización de texto en español a glosas LSB y deletreo (RN02)."""

import re
import unicodedata


class GlosaTranslatorService:
    """Convierte frases en español en secuencias ordenadas de clips LSB."""

    STOPWORDS = {
        "el",
        "la",
        "los",
        "las",
        "un",
        "una",
        "unos",
        "unas",
        "de",
        "del",
        "al",
        "y",
        "o",
        "en",
        "a",
        "por",
        "para",
        "con",
    }

    FRASES_COMPUESTAS = {
        ("buenos", "dias"): "BUENOS_DIAS",
        ("por", "favor"): "POR_FAVOR",
        ("la", "paz"): "LA_PAZ",
    }

    @staticmethod
    def _quitar_acentos_conservando_enie(texto: str) -> str:
        """Normaliza vocales acentuadas y diéresis sin alterar la letra ñ."""
        protegido = texto.replace("ñ", "\x00").replace("Ñ", "\x00")
        normalizado = unicodedata.normalize("NFD", protegido)
        sin_diacriticos = "".join(
            ch for ch in normalizado if unicodedata.category(ch) != "Mn"
        )
        return sin_diacriticos.replace("\x00", "ñ")

    def limpiar_texto(self, texto: str) -> list[str]:
        """Normaliza texto en español y retorna tokens/glosas en mayúsculas."""
        limpio = self._quitar_acentos_conservando_enie(texto.strip().lower())
        limpio = re.sub(r"[^a-zñ0-9\s]", " ", limpio)
        palabras_crudas = [p for p in limpio.split() if p]

        tokens: list[str] = []
        i = 0
        while i < len(palabras_crudas):
            if i + 1 < len(palabras_crudas):
                par = (palabras_crudas[i], palabras_crudas[i + 1])
                if par in self.FRASES_COMPUESTAS:
                    tokens.append(self.FRASES_COMPUESTAS[par])
                    i += 2
                    continue

            palabra = palabras_crudas[i]
            if palabra not in self.STOPWORDS:
                tokens.append(palabra.upper())
            i += 1

        return tokens

    def resolver_secuencia_clips(
        self,
        texto: str,
        mapa_clips: dict[str, str],
    ) -> tuple[list[str], list[str]]:
        """Mapea cada token a su clip LSB o lo deletrea letra por letra (RN02)."""
        tokens = self.limpiar_texto(texto)
        glosas_utilizadas: list[str] = []
        rutas_clips: list[str] = []

        for token in tokens:
            if token in mapa_clips:
                glosas_utilizadas.append(token)
                rutas_clips.append(mapa_clips[token])
                continue

            for letra in token:
                if letra in mapa_clips:
                    glosas_utilizadas.append(letra)
                    rutas_clips.append(mapa_clips[letra])

        if not glosas_utilizadas:
            raise ValueError(
                "No se encontraron glosas ni caracteres válidos para generar el video LSB."
            )

        return glosas_utilizadas, rutas_clips
