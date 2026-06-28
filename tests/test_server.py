import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import serve


class ApiHandlerUnitTest(unittest.TestCase):
    def test_read_json_body(self):
        handler = object.__new__(serve.QuietHandler)
        body = b'{"value":"10.1000/example"}'
        handler.headers = {"Content-Length": str(len(body))}
        handler.rfile = io.BytesIO(body)

        self.assertEqual(handler.read_json_body(), {"value": "10.1000/example"})

    def test_post_manual_item_uses_queue(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            config = Path(tmpdir) / "sources.json"
            queue = Path(tmpdir) / "manual_items.json"
            config.write_text(json.dumps({"manual_items": str(queue)}), encoding="utf-8")

            item = serve.add_item("10.1000/example", config)

        self.assertEqual(item["type"], "doi")
        self.assertEqual(item["value"], "10.1000/example")

    def test_read_profile_helper_available(self):
        self.assertIn("keywords", serve.read_profile())

    def test_send_json_writes_response(self):
        handler = object.__new__(serve.QuietHandler)
        handler.wfile = io.BytesIO()
        calls = []

        handler.send_response = lambda status: calls.append(("status", status))
        handler.send_header = lambda key, value: calls.append(("header", key, value))
        handler.end_headers = lambda: calls.append(("end",))

        handler.send_json(201, {"ok": True})

        self.assertIn(("status", 201), calls)
        self.assertEqual(json.loads(handler.wfile.getvalue().decode("utf-8")), {"ok": True})


if __name__ == "__main__":
    unittest.main()
