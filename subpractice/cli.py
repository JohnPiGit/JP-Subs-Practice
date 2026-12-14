"""Command-line interface for launching the translation practice server."""

from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

from .config import ServerConfig, resolve_llmer_js
from .prompt import find_prompt_toml, load_prompt_config
from .server import create_server


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Serve a directory tree of Japanese subtitle .json files for practice."
    )
    parser.add_argument(
        "root",
        type=Path,
        help="Path to the root directory containing episode .json files/directories.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface to bind (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="TCP port to listen on (default: 8000).",
    )
    parser.add_argument(
        "--llmer-js",
        type=Path,
        default=None,
        help="Optional explicit path to llmer.js.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Validate arguments and run the HTTP server."""
    args = parse_args(argv)
    root_dir = args.root.expanduser().resolve()
    if not root_dir.is_dir():
        print(f"Error: root path is not a directory: {root_dir}", file=sys.stderr)
        return 1

    try:
        llmer_path = resolve_llmer_js(args.llmer_js)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if llmer_path is None:
        print(
            "Warning: llmer.js not found in CWD or subpractice/static/. "
            "Translation spoilers work, but LLM boxes will be disabled until llmer.js is provided.",
            file=sys.stderr,
        )

    try:
        prompt_config = load_prompt_config(find_prompt_toml())
    except (FileNotFoundError, tomllib.TOMLDecodeError, ValueError) as exc:
        print(f"Error loading system_prompt.toml: {exc}", file=sys.stderr)
        return 1

    config = ServerConfig(
        root_dir=root_dir,
        prompt_config=prompt_config,
        host=args.host,
        port=args.port,
        llmer_js_path=llmer_path,
    )
    server = create_server(config)
    print(f"Serving {root_dir} at http://{config.host}:{config.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        server.server_close()
    return 0