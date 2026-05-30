"""Transcripción de audio con faster-whisper.

faster-whisper es una reimplementación de Whisper basada en CTranslate2,
optimizada para CPUs modernas (como un Ryzen) usando cuantización int8.
El modelo se carga una sola vez y se reutiliza para cada archivo.
"""

import logging

import config

logger = logging.getLogger(__name__)

# Caché del modelo: se carga la primera vez y se mantiene en memoria.
_model = None


def _get_model():
    """Carga (perezosamente) el modelo de faster-whisper y lo cachea."""
    global _model
    if _model is None:
        # Import diferido para que el script arranque aunque la librería
        # tarde en importarse, y para dar un error claro si falta.
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "Falta la librería 'faster-whisper'. Instálala con:\n"
                "    pip install faster-whisper"
            ) from exc

        logger.info(
            "Cargando modelo Whisper '%s' (device=%s, compute_type=%s)...",
            config.WHISPER_MODEL,
            config.WHISPER_DEVICE,
            config.WHISPER_COMPUTE_TYPE,
        )
        _model = WhisperModel(
            config.WHISPER_MODEL,
            device=config.WHISPER_DEVICE,
            compute_type=config.WHISPER_COMPUTE_TYPE,
            cpu_threads=config.WHISPER_CPU_THREADS,
        )
        logger.info("Modelo cargado.")
    return _model


def transcribe(audio_path) -> str:
    """Transcribe un archivo de audio a texto y devuelve la transcripción.

    Args:
        audio_path: ruta al archivo .mp3 o .wav.

    Returns:
        El texto transcrito completo.
    """
    model = _get_model()

    logger.info("Transcribiendo %s ...", audio_path)
    segments, info = model.transcribe(
        str(audio_path),
        language=config.WHISPER_LANGUAGE,
        beam_size=5,
        vad_filter=True,  # filtra silencios para acelerar y limpiar el texto
    )

    logger.info(
        "Idioma detectado: %s (probabilidad %.2f)",
        info.language,
        info.language_probability,
    )

    # Los segmentos se generan de forma perezosa; concatenamos su texto.
    partes = [segment.text.strip() for segment in segments]
    texto = " ".join(p for p in partes if p)
    logger.info("Transcripción completada (%d caracteres).", len(texto))
    return texto
