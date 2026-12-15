"""Servidor local para el celular del docente (control remoto de Hey Cam).

Corre en un hilo aparte con http.server de la libreria estandar (nada que
instalar). Por eso NUNCA toca la base de datos ni la interfaz:

- Solo LEE una "foto" del estado (estudiantes, objetivos, etapa...) que la
  interfaz le entrega con set_state() cada vez que algo cambia.
- Lo que manda el celular (una nota, deshacer) se valida aqui con las reglas
  puras de core.observations y se deja en una COLA; la interfaz la vacia
  desde su propio hilo con pending() y es ella la que guarda.
- Cada sesion tiene un codigo secreto en la direccion (?t=...): sin el
  codigo correcto el servidor no responde nada util.
- Solo escucha mientras el docente lo activa; stop() lo apaga.
"""

import json
import queue
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from core.observations import (
    Objective,
    ObservationError,
    check_note,
    clean_detail,
)

DEFAULT_PORT = 8765
PORT_TRIES = 10       # si 8765 esta ocupado, prueba 8766, 8767...
MAX_BODY = 4096       # bytes; una nota es mucho mas pequena
SLIDE_ACTIONS = ("next", "previous", "black", "white")
CONNECTED_SECONDS = 12   # el celular consulta cada 5 s: si pasan 12, ya no esta


class CompanionError(Exception):
    """No se pudo abrir el servidor del celular, con un mensaje legible."""


class CompanionServer:
    def __init__(self, page_html="", host="0.0.0.0", port=DEFAULT_PORT):
        self.token = secrets.token_urlsafe(8)
        self._page = page_html.encode("utf-8")
        self._host = host
        self._port = port
        self._lock = threading.Lock()
        self._state = {}
        self._state_json = b"{}"
        self._queue = queue.Queue()
        self._httpd = None
        self._thread = None
        self._last_seen = None   # ultima vez que el celular hablo con el servidor

    # ---------- encender y apagar ----------

    @property
    def running(self):
        return self._httpd is not None

    @property
    def port(self):
        return self._httpd.server_address[1] if self._httpd else None

    def start(self):
        """Empieza a escuchar. Devuelve el puerto. Lanza CompanionError."""
        if self.running:
            return self.port
        handler = self._make_handler()
        if self._port == 0:
            ports = [0]   # el sistema elige uno libre (para las pruebas)
        else:
            ports = range(self._port, self._port + PORT_TRIES)
        last_error = None
        for port in ports:
            try:
                self._httpd = ThreadingHTTPServer((self._host, port), handler)
                break
            except OSError as error:
                last_error = error
        else:
            raise CompanionError(
                f"No se pudo abrir el servidor del celular: {last_error}"
            )
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, daemon=True
        )
        self._thread.start()
        return self.port

    def stop(self):
        if not self.running:
            return
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=2)
        self._httpd = None
        self._thread = None

    def address(self, ip):
        """Direccion completa para abrir en el celular."""
        return f"http://{ip}:{self.port}/?t={self.token}"

    # ---------- lo que usa la interfaz (su propio hilo) ----------

    def set_state(self, state):
        """Nueva foto del estado. `state` es un dict con datos simples:
        students [{number, name}], objectives [{code, label}], lesson,
        stage... La interfaz entrega uno nuevo cada vez; no se modifica."""
        data = json.dumps(state, ensure_ascii=False).encode("utf-8")
        with self._lock:
            self._state = state
            self._state_json = data

    def phone_connected(self, now=None, window=CONNECTED_SECONDS):
        """True si el celular hablo con el servidor hace poco."""
        with self._lock:
            seen = self._last_seen
        if seen is None:
            return False
        now = time.monotonic() if now is None else now
        return now - seen <= window

    def _touch(self):
        with self._lock:
            self._last_seen = time.monotonic()

    def pending(self):
        """Saca de la cola todo lo que mando el celular, en orden."""
        items = []
        while True:
            try:
                items.append(self._queue.get_nowait())
            except queue.Empty:
                return items

    # ---------- interno (hilo del servidor) ----------

    def _accept_note(self, data):
        """Valida una nota contra la foto actual y la deja en la cola."""
        with self._lock:
            state = self._state
        numbers = {s["number"] for s in state.get("students", [])}
        objectives = [
            Objective(o["code"], o["label"]) for o in state.get("objectives", [])
        ]
        try:
            number = int(data.get("number"))
        except (TypeError, ValueError):
            raise ObservationError("Numero de estudiante no valido.") from None
        if number not in numbers:
            raise ObservationError(f"No hay estudiante numero {number}.")
        code, modifier, aspect = check_note(
            data.get("code", ""),
            data.get("modifier", ""),
            objectives,
            data.get("aspect") or "",
        )
        item = {
            "kind": "note",
            "number": number,
            "code": code,
            "modifier": modifier,
            "aspect": aspect,
            "detail": clean_detail(data.get("detail")),
        }
        self._queue.put(item)
        return item

    def _make_handler(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            # Conexion abierta entre toques (mas rapido con el hotspot);
            # una conexion sin uso se cierra sola a los 30 s
            protocol_version = "HTTP/1.1"
            timeout = 30
            def log_message(self, fmt, *args):
                pass   # sin ruido en la consola

            def _send(self, status, body, kind="application/json"):
                self.send_response(status)
                self.send_header("Content-Type", f"{kind}; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _json(self, status, value):
                body = json.dumps(value, ensure_ascii=False).encode("utf-8")
                self._send(status, body)

            def _authorized(self, url):
                token = parse_qs(url.query).get("t", [""])[0]
                return secrets.compare_digest(
                    token.encode("utf-8"), server.token.encode("utf-8")
                )

            def do_GET(self):
                url = urlparse(self.path)
                if not self._authorized(url):
                    return self._json(403, {"error": "Codigo de sesion incorrecto."})
                server._touch()   # el celular (con el codigo correcto) esta aqui
                if url.path == "/":
                    return self._send(200, server._page, "text/html")
                if url.path == "/api/state":
                    with server._lock:
                        body = server._state_json
                    return self._send(200, body)
                return self._json(404, {"error": "No existe."})

            def do_POST(self):
                url = urlparse(self.path)
                if not self._authorized(url):
                    return self._json(403, {"error": "Codigo de sesion incorrecto."})
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_BODY:
                    return self._json(413, {"error": "Mensaje demasiado grande."})
                try:
                    data = json.loads(self.rfile.read(length) or b"{}")
                except ValueError:
                    return self._json(400, {"error": "Mensaje no valido."})
                if not isinstance(data, dict):
                    return self._json(400, {"error": "Mensaje no valido."})
                if url.path == "/api/note":
                    try:
                        item = server._accept_note(data)
                    except ObservationError as error:
                        return self._json(400, {"error": str(error)})
                    return self._json(202, {"queued": True, "note": item})
                if url.path == "/api/slide":
                    action = data.get("action")
                    if action not in SLIDE_ACTIONS:
                        return self._json(400, {"error": "Orden de slides no valida."})
                    server._queue.put({"kind": "slide", "action": action})
                    return self._json(202, {"queued": True})
                if url.path == "/api/undo":
                    server._queue.put({"kind": "undo"})
                    return self._json(202, {"queued": True})
                return self._json(404, {"error": "No existe."})

        return Handler