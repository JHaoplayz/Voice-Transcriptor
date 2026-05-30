#!/usr/bin/env python3
"""Transcriptor de voz automático.

Vigila la carpeta /audios y, cada vez que aparece un nuevo archivo .mp3 o .wav:
  1. Lo transcribe a texto con faster-whisper (Whisper local y gratuito).
  2. Genera un resumen con el backend configurado.
  3. Guarda un .txt con la transcripción y el resumen en /transcripciones.

Uso:
    python main.py            # vigila la carpeta en tiempo real
    python main.py --once      # procesa los audios ya existentes y sale

Ajusta el comportamiento con variables de entorno (ver config.py), por ejemplo:
    WHISPER_MODEL=base SUMMARY_BACKEND=local python main.py
"""

import argparse
import logging
import sys
import time
from pathlib import Path

import config
from summarizer import summarize
from transcriber import transcribe

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("voice-transcriptor")


def procesar_audio(audio_path: Path) -> None:
    """Transcribe y resume un único archivo de audio, guardando el .txt."""
    audio_path = Path(audio_path)

    if audio_path.suffix.lower() not in config.SUPPORTED_EXTENSIONS:
        return

    salida = config.OUTPUT_DIR / f"{audio_path.stem}.txt"
    if salida.exists():
        logger.info("Ya existe '%s', se omite. Bórralo para reprocesar.",
                    salida.name)
        return

    logger.info("=== Procesando: %s ===", audio_path.name)
    try:
        _esperar_archivo_estable(audio_path)
        texto = transcribe(audio_path)
        resumen = summarize(texto)
        _guardar(salida, audio_path.name, texto, resumen)
        logger.info("Listo. Resultado en: %s", salida)
    except Exception:  # noqa: BLE001
        logger.exception("Error procesando %s", audio_path.name)


def _guardar(salida: Path, nombre_audio: str, texto: str, resumen: str) -> None:
    """Escribe el archivo .txt con resumen y transcripción."""
    contenido = (
        f"Archivo de audio: {nombre_audio}\n"
        f"{'=' * 60}\n\n"
        f"RESUMEN\n"
        f"{'-' * 60}\n"
        f"{resumen}\n\n"
        f"TRANSCRIPCIÓN COMPLETA\n"
        f"{'-' * 60}\n"
        f"{texto}\n"
    )
    salida.write_text(contenido, encoding="utf-8")


def _esperar_archivo_estable(audio_path: Path, intentos: int = 10) -> None:
    """Espera a que el archivo termine de copiarse (tamaño estable).

    Al copiar un archivo grande a la carpeta, el evento de creación puede
    dispararse antes de que la copia termine. Esperamos a que el tamaño deje
    de cambiar antes de transcribir.
    """
    ultimo = -1
    for _ in range(intentos):
        try:
            actual = audio_path.stat().st_size
        except FileNotFoundError:
            time.sleep(0.5)
            continue
        if actual == ultimo and actual > 0:
            return
        ultimo = actual
        time.sleep(0.5)


def procesar_existentes() -> None:
    """Procesa todos los audios que ya están en la carpeta."""
    audios = sorted(
        p for p in config.AUDIOS_DIR.iterdir()
        if p.suffix.lower() in config.SUPPORTED_EXTENSIONS
    )
    if not audios:
        logger.info("No hay audios pendientes en %s.", config.AUDIOS_DIR)
    for audio in audios:
        procesar_audio(audio)


def vigilar() -> None:
    """Vigila la carpeta /audios en tiempo real con watchdog."""
    try:
        from watchdog.events import FileSystemEventHandler
        from watchdog.observers import Observer
    except ImportError:
        logger.error(
            "Falta la librería 'watchdog'. Instálala con: pip install watchdog\n"
            "Mientras tanto, puedes usar 'python main.py --once'."
        )
        sys.exit(1)

    class Handler(FileSystemEventHandler):
        def on_created(self, event):
            if not event.is_directory:
                procesar_audio(Path(event.src_path))

        def on_moved(self, event):
            # Algunos sistemas/copias generan un evento 'moved' al finalizar.
            if not event.is_directory:
                procesar_audio(Path(event.dest_path))

    observer = Observer()
    observer.schedule(Handler(), str(config.AUDIOS_DIR), recursive=False)
    observer.start()
    logger.info("Vigilando %s ... (Ctrl+C para salir)", config.AUDIOS_DIR)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Deteniendo...")
        observer.stop()
    observer.join()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--once",
        action="store_true",
        help="Procesa los audios existentes y termina (sin vigilar).",
    )
    args = parser.parse_args()

    config.ensure_dirs()
    logger.info("Carpeta de audios:        %s", config.AUDIOS_DIR)
    logger.info("Carpeta de resultados:    %s", config.OUTPUT_DIR)
    logger.info("Modelo Whisper:           %s", config.WHISPER_MODEL)
    logger.info("Backend de resumen:       %s", config.SUMMARY_BACKEND)

    # Siempre procesamos primero lo que ya hubiera en la carpeta.
    procesar_existentes()

    if not args.once:
        vigilar()


if __name__ == "__main__":
    main()
