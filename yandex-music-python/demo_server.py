"""Tiny local HTTP server for the offline demo page.

The demo gives a way to check the equalizer and the spectrum without an
account. It is intentionally restricted to two files and only listens on
the loopback interface.
"""

from __future__ import annotations

import logging
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from app_settings import ASSETS_DIR

log = logging.getLogger("ymusic.demo")

MIME_TYPES = {
    "/": "text/html; charset=utf-8",
    "/demo.html": "text/html; charset=utf-8",
    "/demo.wav": "audio/wav",
}


class _DemoHandler(BaseHTTPRequestHandler):
    server_version = "YandexMusicDemo/1.0"
    protocol_version = "HTTP/1.1"
    assets_dir = ASSETS_DIR

    def log_message(self, fmt: str, *args) -> None:
        log.debug("demo: " + fmt, *args)

    def _html(self) -> bytes:
        return (self.assets_dir / "demo.html").read_bytes()

    def _audio(self) -> bytes:
        return (self.assets_dir / "demo.wav").read_bytes()

    def _send_bytes(self, data: bytes, content_type: str, status: int = HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _serve_audio(self) -> None:
        data = self._audio()
        total = len(data)
        range_header = self.headers.get("Range", "")
        start = 0
        end = total - 1
        partial = False

        if range_header.startswith("bytes="):
            spec = range_header[6:].split(",", 1)[0].strip()
            if "-" in spec:
                left, right = spec.split("-", 1)
                try:
                    if left:
                        start = int(left)
                        if right:
                            end = min(int(right), total - 1)
                    else:
                        length = int(right)
                        start = max(0, total - length)
                    partial = 0 <= start <= end < total
                except ValueError:
                    partial = False

        if partial:
            chunk = data[start : end + 1]
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
        else:
            start = 0
            chunk = data
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(chunk)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(chunk)

    def do_HEAD(self) -> None:  # noqa: N802 (http.server API)
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802 (http.server API)
        path = urlparse(self.path).path
        try:
            if path in ("/", "/index.html", "/demo.html"):
                self._send_bytes(self._html(), MIME_TYPES["/"])
            elif path == "/demo.wav":
                self._serve_audio()
            elif path == "/favicon.ico":
                self.send_response(HTTPStatus.NO_CONTENT)
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                self.send_error(HTTPStatus.NOT_FOUND)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            log.warning("demo request failed: %s", exc)
            try:
                self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR)
            except Exception:
                pass


class DemoServer:
    """Owns the loopback HTTP server and its background thread."""

    def __init__(self, assets_dir: Path = ASSETS_DIR) -> None:
        self.assets_dir = assets_dir
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        if not self._server:
            raise RuntimeError("Demo server is not running")
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}/"

    def start(self) -> str:
        if self._server:
            return self.url
        if not (self.assets_dir / "demo.html").exists() or not (self.assets_dir / "demo.wav").exists():
            raise FileNotFoundError("Demo assets are missing")
        _DemoHandler.assets_dir = self.assets_dir
        server = ThreadingHTTPServer(("127.0.0.1", 0), _DemoHandler)
        server.daemon_threads = True
        self._server = server
        self._thread = threading.Thread(target=server.serve_forever, name="ym-demo", daemon=True)
        self._thread.start()
        log.info("Demo page: %s", self.url)
        return self.url

    def stop(self) -> None:
        server, thread = self._server, self._thread
        self._server = None
        self._thread = None
        if not server:
            return
        try:
            server.shutdown()
        except Exception:
            pass
        try:
            server.server_close()
        except Exception:
            pass
        if thread and thread.is_alive():
            thread.join(timeout=1.5)
