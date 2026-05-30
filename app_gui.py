#!/usr/bin/env python3
"""Interfaz gráfica de escritorio para el transcriptor de voz.

UI básica hecha con Tkinter (incluido en Python, sin dependencias extra). Permite:
  * Elegir un audio (.mp3/.wav) y transcribirlo + resumirlo.
  * Arrancar/parar la vigilancia automática de la carpeta audios/.
  * Ver la lista de resultados y leer la transcripción + resumen de cada uno.

El trabajo pesado (transcripción) se ejecuta en hilos aparte para que la
ventana no se congele. La comunicación con la UI se hace mediante una cola.

Uso:
    python app_gui.py
"""

import queue
import shutil
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

import config
import main as core  # reutilizamos procesar_audio() y el guardado


class TranscriptorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Voice-Transcriptor 🎙️")
        self.root.geometry("820x560")
        self.root.minsize(680, 460)

        # Cola para enviar mensajes desde los hilos de trabajo a la UI.
        self._msgs: "queue.Queue[tuple[str, object]]" = queue.Queue()
        self._observer = None  # vigilante de watchdog (si está activo)

        config.ensure_dirs()
        self._build_ui()
        self._refrescar_lista()
        self.root.after(150, self._procesar_cola)

    # --- Construcción de la interfaz -------------------------------------

    def _build_ui(self) -> None:
        # Barra superior con los botones de acción.
        barra = ttk.Frame(self.root, padding=8)
        barra.pack(fill=tk.X)

        ttk.Button(
            barra, text="📂 Elegir audio…", command=self._elegir_audio
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.btn_vigilar = ttk.Button(
            barra, text="▶ Vigilar carpeta", command=self._toggle_vigilancia
        )
        self.btn_vigilar.pack(side=tk.LEFT, padx=6)

        ttk.Button(
            barra, text="🔄 Refrescar", command=self._refrescar_lista
        ).pack(side=tk.LEFT, padx=6)

        ttk.Label(
            barra, text=f"Modelo: {config.WHISPER_MODEL}  |  "
                       f"Resumen: {config.SUMMARY_BACKEND}"
        ).pack(side=tk.RIGHT)

        # Zona central dividida: lista de resultados | contenido.
        panel = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        panel.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        izq = ttk.Frame(panel)
        ttk.Label(izq, text="Transcripciones").pack(anchor=tk.W)
        self.lista = tk.Listbox(izq, width=28, activestyle="dotbox")
        self.lista.pack(fill=tk.BOTH, expand=True)
        self.lista.bind("<<ListboxSelect>>", self._mostrar_seleccion)
        panel.add(izq, weight=1)

        der = ttk.Frame(panel)
        ttk.Label(der, text="Resultado").pack(anchor=tk.W)
        self.texto = scrolledtext.ScrolledText(der, wrap=tk.WORD, state=tk.DISABLED)
        self.texto.pack(fill=tk.BOTH, expand=True)
        panel.add(der, weight=3)

        # Barra de estado inferior.
        self.estado = tk.StringVar(value="Listo.")
        ttk.Label(
            self.root, textvariable=self.estado, relief=tk.SUNKEN,
            anchor=tk.W, padding=4
        ).pack(fill=tk.X, side=tk.BOTTOM)

    # --- Acciones de usuario ---------------------------------------------

    def _elegir_audio(self) -> None:
        ruta = filedialog.askopenfilename(
            title="Elige un audio",
            filetypes=[("Audio", "*.mp3 *.wav"), ("Todos", "*.*")],
        )
        if not ruta:
            return
        origen = Path(ruta)
        # Copiamos el audio a la carpeta vigilada (si no está ya allí).
        destino = config.AUDIOS_DIR / origen.name
        if origen.resolve() != destino.resolve():
            try:
                shutil.copy2(origen, destino)
            except OSError as exc:
                messagebox.showerror("Error", f"No se pudo copiar el audio:\n{exc}")
                return
        self._procesar_en_hilo(destino)

    def _toggle_vigilancia(self) -> None:
        if self._observer is None:
            self._iniciar_vigilancia()
        else:
            self._detener_vigilancia()

    def _iniciar_vigilancia(self) -> None:
        try:
            from watchdog.events import FileSystemEventHandler
            from watchdog.observers import Observer
        except ImportError:
            messagebox.showerror(
                "Falta watchdog",
                "La vigilancia automática necesita la librería 'watchdog'.\n"
                "Instálala con:  pip install watchdog",
            )
            return

        app = self

        class Handler(FileSystemEventHandler):
            def on_created(self, event):
                if not event.is_directory:
                    app._procesar_en_hilo(Path(event.src_path))

            def on_moved(self, event):
                if not event.is_directory:
                    app._procesar_en_hilo(Path(event.dest_path))

        self._observer = Observer()
        self._observer.schedule(Handler(), str(config.AUDIOS_DIR), recursive=False)
        self._observer.start()
        self.btn_vigilar.config(text="⏹ Parar vigilancia")
        self._set_estado(f"Vigilando {config.AUDIOS_DIR} …")

    def _detener_vigilancia(self) -> None:
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=2)
            self._observer = None
        self.btn_vigilar.config(text="▶ Vigilar carpeta")
        self._set_estado("Vigilancia detenida.")

    # --- Procesamiento en segundo plano ----------------------------------

    def _procesar_en_hilo(self, audio_path: Path) -> None:
        """Lanza la transcripción de un audio en un hilo aparte."""
        if audio_path.suffix.lower() not in config.SUPPORTED_EXTENSIONS:
            return
        self._set_estado(f"Procesando {audio_path.name} … (puede tardar)")
        threading.Thread(
            target=self._trabajo, args=(audio_path,), daemon=True
        ).start()

    def _trabajo(self, audio_path: Path) -> None:
        try:
            core.procesar_audio(audio_path)
            self._msgs.put(("hecho", audio_path.name))
        except Exception as exc:  # noqa: BLE001
            self._msgs.put(("error", f"{audio_path.name}: {exc}"))

    def _procesar_cola(self) -> None:
        """Revisa periódicamente la cola y actualiza la UI (hilo principal)."""
        try:
            while True:
                tipo, dato = self._msgs.get_nowait()
                if tipo == "hecho":
                    self._set_estado(f"Listo: {dato}")
                    self._refrescar_lista()
                elif tipo == "error":
                    self._set_estado(f"Error: {dato}")
                    messagebox.showerror("Error al procesar", str(dato))
        except queue.Empty:
            pass
        self.root.after(150, self._procesar_cola)

    # --- Lista y visualización de resultados -----------------------------

    def _refrescar_lista(self) -> None:
        self.lista.delete(0, tk.END)
        for txt in sorted(config.OUTPUT_DIR.glob("*.txt")):
            self.lista.insert(tk.END, txt.name)

    def _mostrar_seleccion(self, _event=None) -> None:
        sel = self.lista.curselection()
        if not sel:
            return
        nombre = self.lista.get(sel[0])
        ruta = config.OUTPUT_DIR / nombre
        try:
            contenido = ruta.read_text(encoding="utf-8")
        except OSError as exc:
            contenido = f"No se pudo leer el archivo:\n{exc}"
        self.texto.config(state=tk.NORMAL)
        self.texto.delete("1.0", tk.END)
        self.texto.insert("1.0", contenido)
        self.texto.config(state=tk.DISABLED)

    # --- Utilidades ------------------------------------------------------

    def _set_estado(self, mensaje: str) -> None:
        self.estado.set(mensaje)

    def on_close(self) -> None:
        self._detener_vigilancia()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    app = TranscriptorApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
