"""The local page: stdlib HTTP server on 127.0.0.1 with a few JSON endpoints.

    GET  /                          the page
    GET  /api/state                 spend this month + every meme, newest first + the character
    GET  /api/character             the character's words and colour (from character/)
    POST /api/memes                 raw image body, X-Filename header -> {"id"}
    POST /api/balance               {"usd"} -> the fal credit balance as of now
    POST /api/nfts               {"id"} or {"random": true} -> NFT item (free lookup)
    POST /api/skins              raw image bytes -> SKIN item from any picture (stays local)
    GET  /teach, /api/teach         each trait's record, rule, proposal, guide and pictures
    POST /api/teach/preview         {"trait", "text"} -> the prompt under that rule (free)
    POST /api/teach/rule            {"trait", "text", "expected"} -> save a rule; 409 if changed
    POST /api/teach/try             {"trait", "most"} -> paid: one try each for waiting SKINs
    POST /api/teach/ref             {"trait", "fingerprint"|null} -> star or unstar a reference
    GET  /gallery/<slug>/<fp>.webp  a shared gallery picture
    POST /api/fraug                 {"url"} of a saved try, or {"reset": true} -> fraug for memes
    GET  /api/review                ?status=pending|approved&offset&limit -> SKINs to review
    POST /api/memes/<id>/approve    {"run", "try", "replace"?} -> lock and share it; 409 with
                                    "shared" if the gallery's was made elsewhere
    POST /api/review/bulk           {"approve", "redo", "aside": [ids]} -> grid review in one go
    POST /api/memes/<id>/aside      {"aside": bool} -> park for hand-tuning / back to review
    POST /api/review/rerun-aside    fresh try for every set-aside SKIN; each returns to review
    POST /api/memes/<id>/unlock     owner-only: make an approved SKIN editable again
    GET  /api/gallery               ?q&offset&limit -> the shared gallery, approved here first
    GET  /thumbs/<id>/...           small cached JPEG of a library image
    POST /api/memes/<id>/restart    fresh plain run, then earlier runs move to runs-archive/
    POST /api/memes/<id>/runs       {"note", "prompt"?} -> one paid run (prompt: edited SKIN prompt)
    GET  /api/memes/<id>/prompt     the SKIN prompt under today's rules, and the latest run's
    POST /api/memes/<id>/pick       {"run", "try"} -> copies the try into picked/
    GET  /files/<id>/...            images from the library

Every POST needs the X-Fraug header, which a page on another site can't send without a CORS
preflight this server never answers. Requests must name 127.0.0.1 or localhost as their host,
so a DNS-rebinding page can't reach it under its own name either. Either way, no other
website can spend money through this server.
"""

import json
import mimetypes
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from fraug.gallery import AlreadyShared
from fraug.surfaces.app import App
from fraug.surfaces.studio import (
    CapReached,
    ChainUnreachable,
    Locked,
    ModelFailed,
    NotConfigured,
    NotFound,
    Studio,
)
from fraug.teach import RuleChanged

ROOT = Path(__file__).resolve().parents[3]
HOST = "127.0.0.1"
PORT = 8765
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
_MEME_ROUTE = re.compile(r"^/api/memes/([^/]+)/(runs|pick|approve|restart|aside|unlock)$")
_PROMPT_ROUTE = re.compile(r"^/api/memes/([^/]+)/prompt$")


# What each Studio error becomes on the page. Order matters: the first match wins.
STATUS: dict[type[Exception], HTTPStatus] = {
    NotFound: HTTPStatus.NOT_FOUND,
    Locked: HTTPStatus.CONFLICT,
    RuleChanged: HTTPStatus.CONFLICT,
    AlreadyShared: HTTPStatus.CONFLICT,
    CapReached: HTTPStatus.PAYMENT_REQUIRED,
    ModelFailed: HTTPStatus.BAD_GATEWAY,
    ChainUnreachable: HTTPStatus.BAD_GATEWAY,
    NotConfigured: HTTPStatus.INTERNAL_SERVER_ERROR,
    ValueError: HTTPStatus.BAD_REQUEST,
}


class HttpError(Exception):
    def __init__(self, status: HTTPStatus, message: str):
        super().__init__(message)
        self.status = status


def make_handler(app: App) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # quieter console
            if "/api/" in self.path and self.command == "POST":
                super().log_message(format, *args)

        def do_GET(self) -> None:
            self._handle(self._get)

        def do_POST(self) -> None:
            self._handle(self._post)

        def _handle(self, route) -> None:
            try:
                self._check_host()
                route(urlsplit(self.path).path)
            except HttpError as error:
                self._json({"error": str(error)}, error.status)
            except tuple(STATUS) as error:
                status = next(code for kind, code in STATUS.items() if isinstance(error, kind))
                body = {"error": str(error)}
                if isinstance(error, AlreadyShared):  # the page shows it and asks
                    body["shared"] = app.picture(error.picture)["full"]
                self._json(body, status)
            except Exception as error:  # noqa: BLE001 - never leave the page hanging
                self._json({"error": f"Server error: {error}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def _check_host(self) -> None:
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if host not in ("127.0.0.1", "localhost"):
                raise HttpError(HTTPStatus.FORBIDDEN, "Only reachable as 127.0.0.1 or localhost.")

        def _get(self, path: str) -> None:
            if path in ("/", "/index.html", "/teach"):
                name = "teach.html" if path == "/teach" else "index.html"
                page = resources.files("fraug.surfaces").joinpath(f"static/{name}").read_bytes()
                self._send(page, "text/html; charset=utf-8")
            elif _PROMPT_ROUTE.match(path):
                self._json(app.prompt(unquote(_PROMPT_ROUTE.match(path).group(1))))
            elif path == "/api/teach":
                self._json(app.teaching())
            elif path == "/api/state":
                self._json(app.state())
            elif path == "/api/character":
                self._json(app.studio.words())
            elif path == "/api/gallery":
                query = parse_qs(urlsplit(self.path).query)
                q = query.get("q", [""])[0].strip().lower()[:100]
                offset = max(0, int(query.get("offset", ["0"])[0]))
                limit = min(500, max(0, int(query.get("limit", ["60"])[0])))
                self._json(app.gallery(q, offset, limit))
            elif path == "/api/review":
                query = parse_qs(urlsplit(self.path).query)
                status = query.get("status", ["pending"])[0]
                offset = int(query.get("offset", ["0"])[0])
                limit = min(5000, int(query.get("limit", ["20"])[0]))
                q = query.get("q", [""])[0].strip().lower()[:100]
                self._json(app.review(status, offset, limit, q))
            elif path.startswith("/gallery/"):
                self._send(
                    app.gallery_file(path.removeprefix("/gallery/")).read_bytes(), "image/webp"
                )
            elif path.startswith("/thumbs/"):
                self._send(app.thumbnail(path), "image/jpeg")
            elif path.startswith("/files/"):
                file = app.library_file(path)
                self._send(file.read_bytes(), mimetypes.guess_type(file.name)[0] or "image/png")
            else:
                raise HttpError(HTTPStatus.NOT_FOUND, "Not found.")

        def _post(self, path: str) -> None:
            if self.headers.get("X-Fraug") != "1":
                raise HttpError(HTTPStatus.FORBIDDEN, "Requests must come from the fraug page.")
            body = self._body()
            if path == "/api/memes":
                filename = unquote(self.headers.get("X-Filename") or "meme.png")
                self._json(app.add_meme(body, filename))
                return
            if path.startswith("/api/teach/"):
                self._json(self._teach(path.removeprefix("/api/teach/"), self._json_body(body)))
                return
            if path == "/api/skins":
                filename = unquote(self.headers.get("X-Filename") or "character.png")
                self._json(app.add_skin_image(body, filename))
                return
            if path == "/api/review/bulk":
                data = self._json_body(body)
                ids = lambda key: [str(i) for i in data.get(key, [])][:500]  # noqa: E731
                raw = data.get("reasons") or {}
                reasons = {
                    str(k): [str(r) for r in v][:7] for k, v in raw.items() if isinstance(v, list)
                }
                self._json(app.bulk_review(ids("approve"), ids("redo"), ids("aside"), reasons))
                return
            if path == "/api/review/rerun-aside":
                self._json(app.rerun_aside())
                return
            if path == "/api/balance":
                self._json(app.set_balance(self._json_body(body).get("usd")))
                return
            if path == "/api/fraug":
                data = self._json_body(body)
                self._json(app.choose_fraug(data.get("url"), bool(data.get("reset"))))
                return
            if path == "/api/nfts":
                data = self._json_body(body)
                self._json(app.add_nft(str(data.get("id", ""))[:200], bool(data.get("random"))))
                return
            match = _MEME_ROUTE.match(path)
            if not match:
                raise HttpError(HTTPStatus.NOT_FOUND, "Not found.")
            meme_id, action = unquote(match.group(1)), match.group(2)
            data = self._json_body(body)
            if action == "runs":
                refine = data.get("refine")
                try:
                    refine = (int(refine["run"]), int(refine["try"])) if refine else None
                except (KeyError, TypeError, ValueError) as error:
                    raise HttpError(
                        HTTPStatus.BAD_REQUEST, "refine needs a run and a try."
                    ) from error
                prompt = data.get("prompt")
                prompt = str(prompt)[:20000] if prompt else None
                note = str(data.get("note", ""))[:2000]
                self._json(app.fraugify(meme_id, note, refine, prompt))
            elif action == "unlock":
                self._json(app.unlock(meme_id))
            elif action == "aside":
                self._json(app.set_aside(meme_id, bool(data.get("aside", True))))
            elif action == "restart":
                self._json(app.restart(meme_id))
            elif action == "approve":
                try:
                    run_number, try_number = int(data["run"]), int(data["try"])
                except (KeyError, TypeError, ValueError) as error:
                    raise HttpError(
                        HTTPStatus.BAD_REQUEST, "Approve needs a run and a try."
                    ) from error
                replace = data.get("replace") is True
                self._json(app.approve(meme_id, run_number, try_number, replace=replace))
            else:
                try:
                    run_number, try_number = int(data["run"]), int(data["try"])
                except (KeyError, TypeError, ValueError) as error:
                    raise HttpError(
                        HTTPStatus.BAD_REQUEST, "Pick needs a run and a try."
                    ) from error
                self._json(app.pick(meme_id, run_number, try_number))

        def _teach(self, action: str, data: dict) -> dict:
            def text(key: str) -> str:
                if not isinstance(data.get(key), str):
                    raise HttpError(HTTPStatus.BAD_REQUEST, f"{key} is missing.")
                return data[key]

            if action == "preview":
                return app.preview_rule(text("trait"), text("text"))
            if action == "rule":
                return app.save_rule(text("trait"), text("text"), text("expected"))
            if action == "try":
                if type(data.get("most")) is not int:
                    raise HttpError(HTTPStatus.BAD_REQUEST, "most must be a number.")
                return app.try_rule(text("trait"), data["most"])
            if action == "ref":
                clear = data.get("fingerprint") is None
                return app.star(text("trait"), None if clear else text("fingerprint"))
            raise HttpError(HTTPStatus.NOT_FOUND, "Not found.")

        def _body(self) -> bytes:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_UPLOAD_BYTES:
                raise HttpError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "That file is over 25 MB.")
            return self.rfile.read(length)

        @staticmethod
        def _json_body(body: bytes) -> dict:
            try:
                data = json.loads(body or b"{}")
            except ValueError as error:
                raise HttpError(HTTPStatus.BAD_REQUEST, "Request body isn't JSON.") from error
            if not isinstance(data, dict):
                raise HttpError(HTTPStatus.BAD_REQUEST, "Request body must be a JSON object.")
            return data

        def _json(self, data: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
            self._send(json.dumps(data).encode(), "application/json", status)

        def _send(self, data: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    return Handler


def make_server(app: App, *, port: int = PORT) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((HOST, port), make_handler(app))


def main() -> None:
    # Stops with "run make init" if there are no local settings yet.
    app = App(studio=Studio.load(ROOT))
    server = make_server(app)
    print(f"fraug input fraug output: http://{HOST}:{PORT}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
