# Voice-Transcriptor 🎙️→📝

Transcribe automáticamente tus audios y te deja un **resumen en `.txt`**.

Cada vez que metes un archivo `.mp3` o `.wav` en la carpeta **`audios/`**, el
script lo detecta, lo **transcribe a texto** con
[`faster-whisper`](https://github.com/SYSTRAN/faster-whisper) (la versión local
y gratuita de Whisper, optimizada para CPUs modernas como un **Ryzen**) y genera
un **resumen** que guarda en la carpeta `transcripciones/`.

---

## ✨ Características

- **100 % local y gratis** para transcribir: no se sube nada a internet.
- **Optimizado para CPU** gracias a `faster-whisper` + cuantización `int8`.
- **Vigilancia automática** de la carpeta `audios/` (no hay que ejecutar nada
  por cada archivo).
- **Resumen flexible** con tres backends:
  - `extractive` (por defecto): sin dependencias extra ni conexión.
  - `local`: modelo de Hugging Face, gratis y sin conexión tras la 1ª descarga.
  - `openai`: API de OpenAI (requiere clave).

---

## 🚀 Instalación

Necesitas **Python 3.9+** y **[ffmpeg](https://ffmpeg.org/)** instalado en el
sistema (faster-whisper lo usa para leer `.mp3`).

```bash
# 1. (recomendado) crea un entorno virtual
python -m venv venv
source venv/bin/activate        # en Windows: venv\Scripts\activate

# 2. instala las dependencias base
pip install -r requirements.txt
```

> En Ubuntu/Debian: `sudo apt install ffmpeg`
> En Windows (con winget): `winget install Gyan.FFmpeg`

---

## ▶️ Uso

### Opción A — Interfaz gráfica (escritorio)

```bash
python app_gui.py
```

Abre una ventana donde puedes:
- **📂 Elegir audio…** para transcribir un archivo concreto.
- **▶ Vigilar carpeta** para que procese automáticamente todo lo que metas en `audios/`.
- Ver la **lista de transcripciones** y leer el resumen + texto completo de cada una.

La transcripción corre en segundo plano, así que la ventana no se congela.

> En Linux, Tkinter a veces va aparte: `sudo apt install python3-tk`.
> En Windows y macOS suele venir incluido con Python.

### Opción B — Línea de comandos

```bash
# Vigila la carpeta audios/ en tiempo real
python main.py

# O procesa solo lo que ya hay y termina
python main.py --once
```

Ahora arrastra un `.mp3` o `.wav` a la carpeta **`audios/`**. Al poco aparecerá
un archivo con el mismo nombre y extensión `.txt` en **`transcripciones/`**, con
este formato:

```
Archivo de audio: reunion.mp3
============================================================

RESUMEN
------------------------------------------------------------
...resumen aquí...

TRANSCRIPCIÓN COMPLETA
------------------------------------------------------------
...transcripción completa aquí...
```

---

## ⚙️ Configuración

Todo se ajusta con **variables de entorno** (ver `config.py`). Las más útiles:

| Variable               | Por defecto    | Descripción                                             |
| ---------------------- | -------------- | ------------------------------------------------------- |
| `WHISPER_MODEL`        | `small`        | `tiny`, `base`, `small`, `medium`, `large-v3`           |
| `WHISPER_DEVICE`       | `cpu`          | `cpu` o `cuda` (si tienes GPU NVIDIA)                   |
| `WHISPER_COMPUTE_TYPE` | `int8`         | `int8` es el más rápido/ligero en CPU                   |
| `WHISPER_LANGUAGE`     | `es`           | Idioma del audio; vacío = detección automática          |
| `SUMMARY_BACKEND`      | `extractive`   | `extractive`, `local` o `openai`                        |
| `OPENAI_API_KEY`       | —              | Clave de OpenAI (solo si `SUMMARY_BACKEND=openai`)      |

Ejemplos:

```bash
# Más calidad de transcripción (más lento)
WHISPER_MODEL=medium python main.py

# Resumen con modelo local de Hugging Face
SUMMARY_BACKEND=local python main.py     # requiere: pip install transformers torch

# Resumen con la API de OpenAI
SUMMARY_BACKEND=openai OPENAI_API_KEY=sk-... python main.py   # requiere: pip install openai
```

---

## 🧩 Estructura del proyecto

```
Voice-Transcriptor/
├── app_gui.py         # Interfaz gráfica de escritorio (Tkinter)
├── main.py            # Script de consola: vigila la carpeta y orquesta todo
├── transcriber.py     # Transcripción con faster-whisper
├── summarizer.py      # Resumen (extractive / local / openai)
├── config.py          # Configuración por variables de entorno
├── requirements.txt   # Dependencias
├── audios/            # 👈 mete aquí tus .mp3 / .wav
└── transcripciones/   # 👈 aquí aparecen los .txt con resumen + transcripción
```

---

## ❓ Notas

- La primera vez, faster-whisper **descarga el modelo** (unos cientos de MB para
  `small`). Las siguientes veces ya queda en caché.
- Si un `.txt` ya existe, ese audio **se omite**. Borra el `.txt` para reprocesar.
- Si el backend de resumen elegido falla (sin clave, sin red, sin librería), el
  script **no se cae**: usa automáticamente el resumen extractivo de respaldo.
```
