import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import json

USERS = [{"user_id": "U-42", "display_name": "Demo Shopper"}]
ORDERS = [{"order_id": "O-104", "user_id": "U-42", "status": "SHIPPED"}]
STOCK_ROWS = [("MUG-01", "Ceramic mug", "24"), ("BAG-02", "Canvas tote", "8")]


class LegacyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        routes = {
            "/api/users": {"legacy_users": USERS},
            "/api/orders": {"legacy_orders": ORDERS},
            "/api/inventory": {"items": [
                {"sku": sku, "name": name, "available": int(quantity)}
                for sku, name, quantity in STOCK_ROWS
            ]},
        }
        payload = routes.get(urlsplit(self.path).path)
        body = json.dumps(payload if payload is not None else {"error": "Route not found"}).encode()
        self.send_response(200 if payload is not None else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Served-By", "Legacy Monolith")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "8081"))), LegacyHandler).serve_forever()
