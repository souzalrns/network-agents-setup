"""A thin local page for decision cards. Stdlib only, no build step.

``serve(run_dir)`` starts a server on 127.0.0.1 (never a public interface) with a
random token that every request must carry. The page lists pending cards:
options in two equal columns, the recommended one marked, and the actions
*Adiar* / *Decidem sozinhos* / *Decidem e informam* (the last two decide with the
recommended option and leave a standing rule behind).
"""

from __future__ import annotations

import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .cards import (
    add_rule,
    autonomy,
    card_of,
    decide_card,
    defer_card,
    informed_decisions,
    pending_cards,
)

_MAX_BODY = 16_384

PAGE = Path(__file__).with_name("page.html").read_text(encoding="utf-8")


def _cards_payload(run_dir: Path) -> dict[str, Any]:
    return {
        "cards": [
            {"id": r["id"], "title": r.get("title"), "card": card_of(r), "priority": r.get("priority")}
            for r in pending_cards(run_dir)
        ],
        "autonomy": autonomy(run_dir),
        "informed": informed_decisions(run_dir),
    }


def make_handler(run_dir: Path, token: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:  # keep the console quiet
            return

        def _send(self, status: int, body: bytes, ctype: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, obj: Any) -> None:
            self._send(status, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def _authorised(self) -> tuple[bool, str]:
            url = urlparse(self.path)
            given = parse_qs(url.query).get("t", [""])[0]
            return secrets.compare_digest(given, token), url.path

        def do_GET(self) -> None:
            ok, path = self._authorised()
            if not ok:
                self._json(403, {"error": "forbidden"})
            elif path == "/":
                self._send(200, PAGE.encode(), "text/html; charset=utf-8")
            elif path == "/api/cards":
                self._json(200, _cards_payload(run_dir))
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self) -> None:
            ok, path = self._authorised()
            if not ok:
                self._json(403, {"error": "forbidden"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= _MAX_BODY:
                    raise ValueError("bad body size")
                body = json.loads(self.rfile.read(length))
                self._json(200, self._act(path, body))
            except (ValueError, KeyError, TypeError) as exc:
                self._json(400, {"error": str(exc)})

        def _act(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
            rid = body["id"]
            if path == "/api/decide":
                return decide_card(run_dir, rid, option=body["option"], responder_id="web")
            if path == "/api/defer":
                return defer_card(run_dir, rid, by="web")
            if path == "/api/rule":
                mode = body["mode"]
                if mode not in {"auto", "inform"}:
                    raise ValueError("mode must be auto or inform")
                card = next((card_of(r) for r in pending_cards(run_dir) if r["id"] == rid), None)
                if card is None:
                    raise ValueError("card is not pending")
                add_rule(run_dir, card["topic"], mode=mode, by="web")
                return decide_card(
                    run_dir, rid, option=card["recommended"], responder_id="web", inform=mode == "inform"
                )
            raise KeyError("unknown action")

    return Handler


def serve(run_dir: str | Path, *, port: int = 0) -> None:
    """Serve the page on 127.0.0.1 until interrupted. Prints the full URL (with token)."""
    token = secrets.token_urlsafe(16)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(Path(run_dir), token))
    print(f"http://127.0.0.1:{server.server_address[1]}/?t={token}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
