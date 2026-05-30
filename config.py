"""Configuración central del transcriptor de voz.

Todos los parámetros se pueden ajustar mediante variables de entorno, lo que
permite cambiar el comportamiento sin tocar el código. Si una variable no está
definida se usa el valor por defecto indicado aquí.
"""

import os
from pathlib import Path

# --- Rutas ---------------------------------------------------------------

# Carpeta raíz del proyecto (donde vive este archivo).
BASE_DIR = Path(__file__).resolve().parent

# Carpeta vigilada: cada .mp3/.wav que aparezca aquí se procesa.
AUDIOS_DIR = Path(os.getenv("AUDIOS_DIR", BASE_DIR / "audios"))

# Carpeta donde se guardan las transcripciones y los resúmenes (.txt).
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", BASE_DIR / "transcripciones"))

# Extensiones de audio aceptadas.
SUPPORTED_EXTENSIONS = {".mp3", ".wav"}


# --- Whisper (faster-whisper) -------------------------------------------

# Tamaño del modelo: tiny, base, small, medium, large-v3.
# "small" o "base" son un buen equilibrio velocidad/calidad en una CPU Ryzen.
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")

# Dispositivo: "cpu" o "cuda". En un Ryzen sin GPU dedicada usa "cpu".
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")

# Tipo de cómputo. "int8" es el más rápido y ligero en CPU.
# Alternativas: "int8_float16", "float16" (GPU), "float32".
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

# Idioma del audio. Déjalo vacío ("") para detección automática,
# o fija "es", "en", etc. para acelerar y mejorar la precisión.
WHISPER_LANGUAGE = os.getenv("WHISPER_LANGUAGE", "es") or None

# Nº de hilos de CPU. 0 = que faster-whisper decida según el sistema.
WHISPER_CPU_THREADS = int(os.getenv("WHISPER_CPU_THREADS", "0"))


# --- Resumen -------------------------------------------------------------

# Backend de resumen:
#   "local"     -> modelo de transformers (gratis, sin conexión, descarga 1 vez)
#   "openai"    -> API de OpenAI (requiere OPENAI_API_KEY)
#   "extractive"-> resumen extractivo sin dependencias pesadas (siempre disponible)
SUMMARY_BACKEND = os.getenv("SUMMARY_BACKEND", "extractive").lower()

# Modelo local de resumen (solo si SUMMARY_BACKEND="local").
# Modelos multilingües recomendados para español.
LOCAL_SUMMARY_MODEL = os.getenv(
    "LOCAL_SUMMARY_MODEL", "csebuetnlp/mT5_multilingual_XLSum"
)

# Modelo de OpenAI (solo si SUMMARY_BACKEND="openai").
OPENAI_SUMMARY_MODEL = os.getenv("OPENAI_SUMMARY_MODEL", "gpt-4o-mini")

# Clave de la API de OpenAI (solo si SUMMARY_BACKEND="openai").
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Nº de frases del resumen extractivo.
EXTRACTIVE_SENTENCES = int(os.getenv("EXTRACTIVE_SENTENCES", "5"))


def ensure_dirs() -> None:
    """Crea las carpetas de entrada y salida si no existen."""
    AUDIOS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
