"""Number guessing game: find the secret number from 1 to 100 in as few tries as possible.

The server picks the number and counts the tries, so nobody can cheat by
reading the page's code. The 10 best results are kept in memory (they reset
when the app restarts). Signing in is optional; sign_in.py checks who it is.

Routes:
    GET  /                          the game page (files in ./public)
    GET  /healthz                   "ok", for health checks
    POST /api/games                 start a game -> {"id": "..."}
    POST /api/games/<id>/guess      {"guess": 50} -> {"result": "higher" | "lower" | "correct", "tries": 1}
    POST /api/games/<id>/name       {"name": "Ada"} after a win -> the leaderboard
    GET  /api/leaderboard           [{"name": "Ada", "tries": 5}, ...]
    GET  /api/me                    {"can_sign_in": true, "player": "3f2a9c" | null}
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import sign_in

LOWEST, HIGHEST = 1, 100
MAX_GAMES = 10_000  # games kept in memory at once; the oldest go first
GAME_LIFETIME_S = 3600
LEADERBOARD_SIZE = 10
MAX_BODY_BYTES = 1024
NAME = re.compile(r"^[\w .'-]{1,20}$")

PUBLIC = Path(__file__).parent / "public"
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/game.js": ("game.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
GUESS_PATH = re.compile(r"^/api/games/([0-9a-f]{32})/(guess|name)$")

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("game")


@dataclass
class Game:
    secret: int = field(default_factory=lambda: secrets.randbelow(HIGHEST) + LOWEST)
    tries: int = 0
    won: bool = False
    named: bool = False
    started: float = field(default_factory=time.monotonic)


class Store:
    """All games and the leaderboard, safe to use from many requests at once."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._games: dict[str, Game] = {}
        self.leaderboard: list[dict] = []

    def new_game(self) -> str:
        game_id = secrets.token_hex(16)
        with self._lock:
            now = time.monotonic()
            for old_id in [i for i, g in self._games.items() if now - g.started > GAME_LIFETIME_S]:
                del self._games[old_id]
            while len(self._games) >= MAX_GAMES:
                del self._games[next(iter(self._games))]  # dicts keep insertion order
            self._games[game_id] = Game()
        return game_id

    def guess(self, game_id: str, number: int) -> dict:
        with self._lock:
            game = self._games.get(game_id)
            if game is None:
                raise LookupError
            if not game.won:
                game.tries += 1
                game.won = number == game.secret
            if game.won:
                return {"result": "correct", "tries": game.tries}
            return {"result": "higher" if number < game.secret else "lower", "tries": game.tries}

    def add_name(self, game_id: str, name: str) -> list[dict]:
        with self._lock:
            game = self._games.get(game_id)
            if game is None:
                raise LookupError
            if not game.won or game.named:
                raise PermissionError
            game.named = True
            self.leaderboard.append({"name": name, "tries": game.tries})
            self.leaderboard.sort(key=lambda entry: entry["tries"])  # stable: earlier wins ties
            del self.leaderboard[LEADERBOARD_SIZE:]
            return list(self.leaderboard)


store = Store()


class Handler(BaseHTTPRequestHandler):
    server_version = "number-guess"
    sys_version = ""

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/healthz":
            self._send(HTTPStatus.OK, b"ok", "text/plain; charset=utf-8")
        elif path == "/api/leaderboard":
            self._json(HTTPStatus.OK, store.leaderboard)
        elif path == "/api/me":
            user = sign_in.signed_in_user(self.headers)
            # A short form of the ID is enough to show. Use the whole ID to store things for someone.
            self._json(HTTPStatus.OK, {"can_sign_in": sign_in.AVAILABLE, "player": user[:6] if user else None})
        elif path in STATIC_FILES:
            name, content_type = STATIC_FILES[path]
            self._send(HTTPStatus.OK, (PUBLIC / name).read_bytes(), content_type)
        else:
            self._json(HTTPStatus.NOT_FOUND, {"error": "Not found."})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/api/games":
            self._json(HTTPStatus.CREATED, {"id": store.new_game(), "lowest": LOWEST, "highest": HIGHEST})
            return
        match = GUESS_PATH.fullmatch(path)
        if not match:
            self._json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
            return
        game_id, action = match.groups()
        body = self._read_json()
        if body is None:
            return
        try:
            if action == "guess":
                number = body.get("guess")
                if not isinstance(number, int) or isinstance(number, bool) or not LOWEST <= number <= HIGHEST:
                    self._json(HTTPStatus.BAD_REQUEST, {"error": f"Guess a whole number from {LOWEST} to {HIGHEST}."})
                    return
                self._json(HTTPStatus.OK, store.guess(game_id, number))
            else:
                name = body.get("name")
                if not isinstance(name, str) or not NAME.fullmatch(name.strip()):
                    self._json(HTTPStatus.BAD_REQUEST, {"error": "Use a name of 1 to 20 letters, digits or spaces."})
                    return
                self._json(HTTPStatus.OK, store.add_name(game_id, name.strip()))
        except LookupError:
            self._json(HTTPStatus.NOT_FOUND, {"error": "That game has ended. Start a new one."})
        except PermissionError:
            self._json(HTTPStatus.CONFLICT, {"error": "Only a won game can go on the leaderboard, once."})

    def _read_json(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if not 0 < length <= MAX_BODY_BYTES:
            self.close_connection = True
            self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "The request is empty or too large."})
            return None
        try:
            data = json.loads(self.rfile.read(length))
        except (UnicodeDecodeError, json.JSONDecodeError):
            data = None
        if not isinstance(data, dict):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "The request was not a JSON object."})
            return None
        return data

    def _json(self, status: HTTPStatus, data) -> None:
        self._send(status, json.dumps(data).encode(), "application/json")

    def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        # Paths only: game IDs are left out of the log.
        log.info("%s %s", self.command, GUESS_PATH.sub(r"/api/games/…/\2", self.path.split("?", 1)[0]))


def main() -> None:
    port = int(os.environ.get("PORT", "8080"))
    log.info("listening on port %d", port)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
