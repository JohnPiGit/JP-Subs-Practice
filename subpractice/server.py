"""HTTP request handler and server factory."""

from __future__ import annotations

import json
import mimetypes
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .config import STATIC_DIR, ServerConfig
from .filesystem import (
    build_breadcrumbs,
    list_directory,
    load_episode_json,
    parse_relative_parts,
    resolve_safe_path,
)
from .templates import (
    render_directory_page,
    render_episode_page,
    render_error_page,
)


STATIC_PREFIX = "/__static__/"
BROWSE_PREFIX = "/browse/"


class SubPracticeHandler(BaseHTTPRequestHandler):
    """Serves directory listings, episode practice pages, and static assets."""

    def __init__(self, *args, config: ServerConfig, **kwargs) -> None:
        self.config = config
        super().__init__(*args, **kwargs)

    def do_GET(self) -> None:  # noqa: N802 (BaseHTTPRequestHandler convention)
        """Route GET requests to static files, root, or browsed paths."""
        path = urlparse(self.path).path

        if path == "/favicon.ico":
            self.send_response(HTTPStatus.NO_CONTENT)
            self.end_headers()
            return

        if path.startswith(STATIC_PREFIX):
            self._serve_static(path[len(STATIC_PREFIX):])
            return

        if path == "/":
            self._serve_browse("")
            return

        if path.startswith(BROWSE_PREFIX):
            self._serve_browse(path[len(BROWSE_PREFIX):])
            return

        self._send_error_html(HTTPStatus.NOT_FOUND, "Page not found.")

    def _serve_static(self, asset_name: str) -> None:
        """Serve CSS, practice.js, or llmer.js safely."""
        if asset_name == "llmer.js":
            if self.config.llmer_js_path is None or not self.config.llmer_js_path.is_file():
                self._send_error_html(HTTPStatus.NOT_FOUND, "llmer.js is not configured.")
                return
            self._send_file(self.config.llmer_js_path, "application/javascript; charset=utf-8")
            return

        if asset_name not in ("styles.css", "practice.js"):
            self._send_error_html(HTTPStatus.NOT_FOUND, "Static asset not found.")
            return

        asset_path = STATIC_DIR / asset_name
        content_type, _ = mimetypes.guess_type(asset_path.name)
        mime = f"{content_type or 'application/octet-stream'}; charset=utf-8"
        self._send_file(asset_path, mime)

    def _serve_browse(self, raw_rel_path: str) -> None:
        """Serve either a directory listing or an episode .json practice page."""
        try:
            parts = parse_relative_parts(raw_rel_path)
            target = resolve_safe_path(self.config.root_dir, parts)
        except (ValueError, PermissionError) as exc:
            self._send_error_html(HTTPStatus.BAD_REQUEST, str(exc))
            return

        if not target.exists():
            self._send_error_html(HTTPStatus.NOT_FOUND, "Path does not exist.")
            return

        root_name = self.config.root_dir.name or str(self.config.root_dir)
        breadcrumbs = build_breadcrumbs(root_name, parts)

        if target.is_dir():
            listing = list_directory(target, parts)
            self._send_html(HTTPStatus.OK, render_directory_page(breadcrumbs, listing))
            return

        if target.is_file() and target.suffix.lower() == ".json":
            self._serve_episode_file(target, breadcrumbs)
            return

        self._send_error_html(HTTPStatus.NOT_FOUND, "Only directories and .json files are served.")

    def _serve_episode_file(self, json_path: Path, breadcrumbs: list) -> None:
        """Load an episode JSON file and render its practice page."""
        try:
            episode = load_episode_json(json_path)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            self._send_error_html(HTTPStatus.BAD_REQUEST, f"Invalid episode JSON: {exc}")
            return

        self._send_html(
                    HTTPStatus.OK,
                    render_episode_page(breadcrumbs, episode, self.config.prompt_config),
                )

    def _send_html(self, status: HTTPStatus, body: str) -> None:
        """Send an HTML UTF-8 response."""
        encoded = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _send_file(self, file_path: Path, content_type: str) -> None:
        """Send a static file from disk."""
        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_error_html(self, status: HTTPStatus, message: str) -> None:
        """Send a formatted HTML error page."""
        self._send_html(status, render_error_page(status.value, message))


def create_server(config: ServerConfig) -> ThreadingHTTPServer:
    """Create a multi-threaded HTTP server bound to the given configuration."""
    handler_cls = partial(SubPracticeHandler, config=config)
    return ThreadingHTTPServer((config.host, config.port), handler_cls)