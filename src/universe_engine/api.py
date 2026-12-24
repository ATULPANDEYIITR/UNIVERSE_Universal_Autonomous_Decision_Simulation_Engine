"""Dependency-free local HTTP API for the UNIVERSE dashboard and scenario tools."""

from __future__ import annotations

import json
import logging
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .engine import run_simulation
from .models import Scenario, ScenarioValidationError

LOGGER = logging.getLogger("universe.http")
MAX_BODY_BYTES = 1_048_576
WEB_ROOT = Path(__file__).with_name("web")
VERSION = "1.1.0"


class UniverseHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class UniverseRequestHandler(BaseHTTPRequestHandler):
    server_version = "UNIVERSE"
    sys_version = ""

    def _headers(self, content_type: str, *, no_store: bool = False) -> None:
        self.send_header("Content-Type", content_type)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'none'",
        )
        self.send_header("Cache-Control", "no-store" if no_store else "public, max-age=300")

    def _json(self, status: HTTPStatus, payload: dict[str, object]) -> None:
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self._headers("application/json; charset=utf-8", no_store=True)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _static(self, relative_path: str) -> None:
        allowed = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/assets/styles.css": ("styles.css", "text/css; charset=utf-8"),
            "/assets/app.js": ("app.js", "text/javascript; charset=utf-8"),
            "/favicon.svg": ("favicon.svg", "image/svg+xml"),
        }
        item = allowed.get(relative_path)
        if item is None:
            self._json(HTTPStatus.NOT_FOUND, {"error": "Resource not found."})
            return
        filename, content_type = item
        try:
            body = (WEB_ROOT / filename).read_bytes()
        except OSError:
            LOGGER.exception("Unable to read a packaged dashboard asset")
            self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Dashboard asset unavailable."})
            return
        self.send_response(HTTPStatus.OK)
        self._headers(content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        path = urlsplit(self.path).path
        if path == "/api/health":
            self._json(
                HTTPStatus.OK,
                {"status": "ok", "service": "UNIVERSE", "version": VERSION},
            )
            return
        self._static(path)

    def _read_json(self) -> dict[str, object] | None:
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length or "")
        except ValueError:
            self._json(
                HTTPStatus.LENGTH_REQUIRED,
                {"error": "A valid Content-Length header is required."},
            )
            return None
        if length <= 0:
            self._json(HTTPStatus.BAD_REQUEST, {"error": "Request body cannot be empty."})
            return None
        if length > MAX_BODY_BYTES:
            self._json(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {"error": "Request body exceeds 1 MiB."},
            )
            return None
        try:
            raw_body = self.rfile.read(length)
            if len(raw_body) != length:
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": "Request body ended before Content-Length bytes were received."},
                )
                return None
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(
                HTTPStatus.BAD_REQUEST,
                {"error": "Request body must contain valid UTF-8 JSON."},
            )
            return None
        if not isinstance(payload, dict):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})
            return None
        return payload

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        path = urlsplit(self.path).path
        if path not in {"/api/simulate", "/api/validate"}:
            self._json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})
            return

        payload = self._read_json()
        if payload is None:
            return
        allowed = {"scenario"} if path == "/api/validate" else {"scenario", "iterations", "seed"}
        unknown = sorted(set(payload) - allowed)
        if unknown:
            self._json(
                HTTPStatus.UNPROCESSABLE_ENTITY,
                {"error": f"Unexpected request field(s): {', '.join(unknown)}."},
            )
            return
        if "scenario" not in payload:
            self._json(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": "'scenario' is required."})
            return

        try:
            scenario = Scenario.from_dict(payload["scenario"])
            if path == "/api/validate":
                normalized = {
                    "name": scenario.name,
                    "description": scenario.description,
                    "loss_threshold": scenario.loss_threshold,
                    "alternatives": [
                        {
                            "id": item.id,
                            "name": item.name,
                            "expected_value": item.expected_value,
                            "volatility": item.volatility,
                            "distribution": item.distribution,
                        }
                        for item in scenario.alternatives
                    ],
                    "agents": [
                        {
                            "id": item.id,
                            "name": item.name,
                            "strategy": item.strategy,
                            "risk_factor": item.risk_factor,
                        }
                        for item in scenario.agents
                    ],
                }
                self._json(
                    HTTPStatus.OK,
                    {
                        "valid": True,
                        "scenario": normalized,
                        "summary": {
                            "alternatives": len(scenario.alternatives),
                            "agents": len(scenario.agents),
                        },
                    },
                )
                return

            iterations = payload.get("iterations", 1_000)
            seed = payload.get("seed", 42)
            result = run_simulation(scenario, iterations=iterations, seed=seed)
        except (ScenarioValidationError, ValueError) as error:
            self._json(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": str(error)})
            return
        except Exception:
            LOGGER.exception("Unexpected simulation failure")
            self._json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "Simulation failed unexpectedly."},
            )
            return
        self._json(HTTPStatus.OK, {"result": result.to_dict()})

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        del explain
        try:
            status = HTTPStatus(code)
        except ValueError:
            status = HTTPStatus.INTERNAL_SERVER_ERROR
        self._json(status, {"error": message or status.phrase})

    def log_message(self, format_string: str, *args: object) -> None:
        LOGGER.info("%s - %s", self.address_string(), format_string % args)


def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Serve the dashboard and API until interrupted."""
    with UniverseHTTPServer((host, port), UniverseRequestHandler) as server:
        actual_host, actual_port = server.server_address[:2]
        print(f"UNIVERSE dashboard: http://{actual_host}:{actual_port}")
        if host not in {"127.0.0.1", "localhost", "::1"}:
            print("WARNING: server is listening beyond loopback; use only on a trusted network.")
        try:
            server.serve_forever(poll_interval=0.25)
        except KeyboardInterrupt:
            print("\nShutting down UNIVERSE.")
        finally:
            server.server_close()
