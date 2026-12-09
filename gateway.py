import http.client
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
ROUTING_FILE = Path(os.getenv("ROUTING_FILE", ROOT / "routing/inventory"))
LEGACY_HOST = os.getenv("LEGACY_HOST", "legacy")
INVENTORY_HOST = os.getenv("INVENTORY_HOST", "inventory")
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}


class GatewayHandler(BaseHTTPRequestHandler):
    def respond(self, status, content_type, body, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def json_error(self, status, message):
        self.respond(status, "application/json", json.dumps({"error": message}).encode())

    def do_GET(self):
        target = urlsplit(self.path)
        path = target.path
        if path in STATIC:
            filename, content_type = STATIC[path]
            self.respond(200, content_type, (ROOT / "static" / filename).read_bytes())
            return
        if path == "/healthz":
            self.respond(200, "application/json", b'{"status":"ok"}')
            return
        if path not in ("/api/users", "/api/orders", "/api/inventory"):
            self.json_error(404, "Route not found")
            return

        host, port = LEGACY_HOST, 8081
        if path == "/api/inventory":
            try:
                route = ROUTING_FILE.read_text(encoding="utf-8").strip()
            except (OSError, UnicodeError):
                route = ""
            if route not in ("legacy", "modern"):
                self.json_error(503, "Inventory routing configuration unavailable")
                return
            if route == "modern":
                host, port = INVENTORY_HOST, 8082

        upstream = http.client.HTTPConnection(host, port, timeout=2)
        try:
            request_target = path + ("?" + target.query if target.query else "")
            upstream.request("GET", request_target)
            response = upstream.getresponse()
            body = response.read()
            headers = {}
            for name in ("X-Served-By", "X-Inventory-Version"):
                value = response.getheader(name)
                if value is not None:
                    headers[name] = value
            status = response.status
            content_type = response.getheader("Content-Type", "application/json")
        except (OSError, http.client.HTTPException):
            self.json_error(502, "Upstream service unavailable")
            return
        finally:
            upstream.close()
        self.respond(status, content_type, body, headers)

    def do_POST(self):
        self.respond(405, "application/json", b'{"error":"Method not allowed"}', {"Allow": "GET"})

    do_PUT = do_PATCH = do_DELETE = do_POST


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "8080"))), GatewayHandler).serve_forever()
