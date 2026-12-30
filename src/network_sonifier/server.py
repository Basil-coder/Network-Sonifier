"""Local-only HTTP dashboard; no write API, external services or packet contents."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import urlsplit

ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


def create_server(session, port=8765):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def send_bytes(self, content, mime, status=200, download=False):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            if download:
                self.send_header("Content-Disposition", 'attachment; filename="network-telemetry.csv"')
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            actual_port = self.server.server_address[1]
            if self.headers.get("Host", "") not in {f"127.0.0.1:{actual_port}", f"localhost:{actual_port}"}:
                self.send_bytes(b"Invalid host", "text/plain", 403)
                return
            path = urlsplit(self.path).path
            if path == "/api/state":
                self.send_bytes(json.dumps(session.snapshot(), allow_nan=False).encode(), "application/json")
            elif path == "/api/export.csv":
                self.send_bytes(session.export_csv().encode(), "text/csv; charset=utf-8", download=True)
            elif path in ASSETS:
                name, mime = ASSETS[path]
                self.send_bytes(files("network_sonifier").joinpath("web", name).read_bytes(), mime)
            else:
                self.send_bytes(b"Not found", "text/plain", 404)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
