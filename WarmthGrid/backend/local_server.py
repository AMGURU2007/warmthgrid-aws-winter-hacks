"""Zero-dependency local HTTP server running the exact Lambda handlers + static frontend."""

from __future__ import annotations

import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT / "frontend"
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

from src.db import LocalMemoryStore, set_store_for_tests  # noqa: E402
from src.handlers import api_handler  # noqa: E402

API_PREFIXES = (
    "/health",
    "/dashboard",
    "/shelters",
    "/donations",
    "/allocate",
    "/claims",
    "/weather",
    "/alerts",
    "/demo",
)


class WarmthGridLocalHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        return  # Keep terminal output tidy; Lambda logs emit JSON

    def _is_api(self, path: str) -> bool:
        clean = path.split("?", 1)[0]
        return any(clean == p or clean.startswith(p + "/") for p in API_PREFIXES)

    def _dispatch_api(self, method: str) -> None:
        clean_path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode("utf-8") if length > 0 else ""
        event: Dict[str, Any] = {
            "requestContext": {"http": {"method": method, "path": clean_path}, "stage": "$default"},
            "headers": dict(self.headers),
            "body": body,
        }
        resp = api_handler(event, None)
        self.send_response(int(resp["statusCode"]))
        for k, v in resp.get("headers", {}).items():
            self.send_header(k, str(v))
        raw = str(resp.get("body", "")).encode("utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _serve_static(self) -> None:
        clean_path = self.path.split("?", 1)[0]
        if clean_path == "/":
            clean_path = "/index.html"
        if clean_path == "/presentation.html":
            target = ROOT / "presentation.html"
        elif clean_path == "/docs/architecture.svg":
            target = ROOT / "docs" / "architecture.svg"
        else:
            target = (FRONTEND_DIR / clean_path.lstrip("/")).resolve()
            if not str(target).startswith(str(FRONTEND_DIR.resolve())):
                self.send_error(403)
                return
        if not target.exists() or target.is_dir():
            self.send_error(404)
            return
        mime, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self) -> None:
        if self._is_api(self.path):
            self._dispatch_api("OPTIONS")
        else:
            self.send_response(200)
            self.end_headers()

    def do_GET(self) -> None:
        if self._is_api(self.path):
            self._dispatch_api("GET")
        else:
            self._serve_static()

    def do_POST(self) -> None:
        if self._is_api(self.path):
            self._dispatch_api("POST")
        else:
            self.send_error(404)

    def do_PATCH(self) -> None:
        if self._is_api(self.path):
            self._dispatch_api("PATCH")
        else:
            self.send_error(404)


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    store = LocalMemoryStore()
    set_store_for_tests(store)
    server = ThreadingHTTPServer(("127.0.0.1", port), WarmthGridLocalHandler)
    print(json.dumps({"event": "local_server_started", "url": f"http://127.0.0.1:{port}", "mode": "local-memory"}))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
