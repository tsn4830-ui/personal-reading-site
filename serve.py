import json
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from socketserver import TCPServer

from tools.add_article import add_item
from tools.fetch_papers import DEFAULT_CONFIG
from tools.profile import read_profile, update_profile_settings


ROOT = Path(__file__).resolve().parent
PORT = 4173


class ReusableTCPServer(TCPServer):
    allow_reuse_address = True


class QuietHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, format, *args):
        print(format % args)

    def send_json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        if self.path == "/api/manual-items":
            path = ROOT / "data" / "manual_items.json"
            items = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
            self.send_json(200, {"items": items})
            return
        if self.path == "/api/profile":
            self.send_json(200, {"profile": read_profile()})
            return
        super().do_GET()

    def do_POST(self):
        try:
            if self.path == "/api/manual-items":
                payload = self.read_json_body()
                value = str(payload.get("value", "")).strip()
                if not value:
                    self.send_json(400, {"error": "value is required"})
                    return
                item = add_item(value, DEFAULT_CONFIG)
                self.send_json(201, {"item": item})
                return
            if self.path == "/api/profile":
                payload = self.read_json_body()
                result = update_profile_settings(payload)
                self.send_json(200, result)
                return
            self.send_json(404, {"error": "not found"})
        except Exception as exc:  # noqa: BLE001 - API should return JSON errors.
            self.send_json(500, {"error": str(exc)})


if __name__ == "__main__":
    with ReusableTCPServer(("127.0.0.1", PORT), QuietHandler) as server:
        print(f"Serving personal reading site at http://127.0.0.1:{PORT}")
        server.serve_forever()
