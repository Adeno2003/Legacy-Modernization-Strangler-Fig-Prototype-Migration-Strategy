import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

# Demo snapshot owned by this process. The legacy service can be offline.
INVENTORY = [
    {"sku": "MUG-01", "name": "Ceramic mug", "available": 24},
    {"sku": "BAG-02", "name": "Canvas tote", "available": 8},
]


class InventoryHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        found = urlsplit(self.path).path == "/api/inventory"
        payload = {"items": INVENTORY} if found else {"error": "Route not found"}
        body = json.dumps(payload).encode()
        self.send_response(200 if found else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Served-By", "Modernized Microservice")
        self.send_header("X-Inventory-Version", "2")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "8082"))), InventoryHandler).serve_forever()
