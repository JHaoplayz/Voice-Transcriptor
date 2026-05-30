"""Generación de resúmenes a partir de la transcripción.

Soporta tres backends configurables mediante SUMMARY_BACKEND en config.py:

  * "extractive": resumen extractivo puro Python, sin dependencias ni conexión.
                  Es el valor por defecto: funciona siempre, al instante.
  * "local":      modelo de Hugging Face (transformers). Gratis y sin conexión
                  tras la primera descarga. Resumen abstractivo de más calidad.
  * "openai":     API de OpenAI. Requiere OPENAI_API_KEY y conexión a internet.
"""

import logging
import re

import config

logger = logging.getLogger(__name__)


def summarize(texto: str) -> str:
    """Devuelve un resumen del texto según el backend configurado."""
    texto = (texto or "").strip()
    if not texto:
        return "(No hay texto que resumir.)"

    backend = config.SUMMARY_BACKEND
    try:
        if backend == "openai":
            return _summarize_openai(texto)
        if backend == "local":
            return _summarize_local(texto)
        return _summarize_extractive(texto)
    except Exception as exc:  # noqa: BLE001
        # Si el backend elegido falla (sin clave, sin red, sin librería...),
        # no perdemos el trabajo: caemos al resumen extractivo.
        logger.warning(
            "El backend de resumen '%s' falló (%s). "
            "Usando resumen extractivo de respaldo.",
            backend,
            exc,
        )
        return _summarize_extractive(texto)


# --- Backend extractivo (sin dependencias) -------------------------------

def _summarize_extractive(texto: str) -> str:
    """Resumen extractivo por frecuencia de palabras (algoritmo clásico).

    Puntúa cada frase según lo frecuentes que son sus palabras en el texto
    y devuelve las N frases mejor puntuadas, en su orden original.
    """
    frases = _dividir_frases(texto)
    n = config.EXTRACTIVE_SENTENCES
    if len(frases) <= n:
        return texto

    # Frecuencia de cada palabra (ignorando muy cortas / vacías).
    palabras = re.findall(r"\b\w+\b", texto.lower())
    stop = _STOPWORDS
    frecuencias: dict[str, int] = {}
    for palabra in palabras:
        if len(palabra) > 2 and palabra not in stop:
            frecuencias[palabra] = frecuencias.get(palabra, 0) + 1

    if not frecuencias:
        return " ".join(frases[:n])

    max_frec = max(frecuencias.values())
    for palabra in frecuencias:
        frecuencias[palabra] /= max_frec

    # Puntuación de cada frase = suma normalizada de frecuencias de sus palabras.
    puntuaciones: list[tuple[int, float]] = []
    for i, frase in enumerate(frases):
        tokens = re.findall(r"\b\w+\b", frase.lower())
        if not tokens:
            puntuaciones.append((i, 0.0))
            continue
        score = sum(frecuencias.get(t, 0.0) for t in tokens) / len(tokens)
        puntuaciones.append((i, score))

    # Elegimos las N mejores y las devolvemos en orden de aparición.
    mejores = sorted(puntuaciones, key=lambda x: x[1], reverse=True)[:n]
    indices = sorted(idx for idx, _ in mejores)
    return " ".join(frases[i] for i in indices)


def _dividir_frases(texto: str) -> list[str]:
    """Divide el texto en frases de forma sencilla."""
    frases = re.split(r"(?<=[.!?])\s+", texto.strip())
    return [f.strip() for f in frases if f.strip()]


# --- Backend local (transformers) ----------------------------------------

_local_pipeline = None


def _summarize_local(texto: str) -> str:
    """Resumen abstractivo con un modelo local de Hugging Face."""
    global _local_pipeline
    if _local_pipeline is None:
        from transformers import pipeline  # import diferido

        logger.info("Cargando modelo local de resumen '%s'...",
                    config.LOCAL_SUMMARY_MODEL)
        _local_pipeline = pipeline(
            "summarization", model=config.LOCAL_SUMMARY_MODEL
        )

    # Los modelos tienen un límite de tokens; troceamos textos largos.
    trozos = _trocear(texto, max_chars=2000)
    resumenes = []
    for trozo in trozos:
        salida = _local_pipeline(
            trozo, max_length=150, min_length=30, do_sample=False
        )
        resumenes.append(salida[0]["summary_text"].strip())

    resumen = " ".join(resumenes)
    # Si seguía siendo largo (varios trozos), resumimos una vez más.
    if len(trozos) > 1 and len(resumen) > 1000:
        salida = _local_pipeline(
            resumen, max_length=200, min_length=40, do_sample=False
        )
        resumen = salida[0]["summary_text"].strip()
    return resumen


# --- Backend OpenAI -------------------------------------------------------

def _summarize_openai(texto: str) -> str:
    """Resumen mediante la API de OpenAI."""
    if not config.OPENAI_API_KEY:
        raise RuntimeError(
            "SUMMARY_BACKEND='openai' pero OPENAI_API_KEY no está definida."
        )

    from openai import OpenAI  # import diferido

    client = OpenAI(api_key=config.OPENAI_API_KEY)
    respuesta = client.chat.completions.create(
        model=config.OPENAI_SUMMARY_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Eres un asistente que resume transcripciones de audio "
                    "en español de forma clara y concisa. Devuelve un resumen "
                    "en pocas frases con los puntos clave."
                ),
            },
            {"role": "user", "content": f"Resume esta transcripción:\n\n{texto}"},
        ],
        temperature=0.3,
    )
    return respuesta.choices[0].message.content.strip()


# --- Utilidades -----------------------------------------------------------

def _trocear(texto: str, max_chars: int) -> list[str]:
    """Trocea el texto en fragmentos de como mucho max_chars, sin cortar frases."""
    frases = _dividir_frases(texto)
    trozos: list[str] = []
    actual = ""
    for frase in frases:
        if len(actual) + len(frase) + 1 > max_chars and actual:
            trozos.append(actual.strip())
            actual = frase
        else:
            actual = f"{actual} {frase}".strip()
    if actual:
        trozos.append(actual.strip())
    return trozos or [texto]


# Palabras vacías comunes en español (lista reducida pero útil).
_STOPWORDS = {
    "que", "los", "las", "una", "uno", "del", "con", "por", "para", "como",
    "más", "este", "esta", "estos", "estas", "ese", "esa", "esos", "esas",
    "pero", "sus", "les", "le", "lo", "la", "el", "en", "de", "se", "no", "un",
    "su", "al", "es", "son", "ya", "yo", "tu", "nos", "muy", "sin", "sobre",
    "entre", "cuando", "todo", "toda", "todos", "todas", "hay", "han", "fue",
    "ha", "he", "porque", "también", "hasta", "desde", "donde", "quien",
    "the", "and", "for", "are", "was", "that", "this", "with", "you",
}
