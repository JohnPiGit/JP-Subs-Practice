"""Configuration models and static asset lookup."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .prompt import PromptConfig

STATIC_DIR = Path(__file__).resolve().parent / "static"


@dataclass(frozen=True, slots=True)
class ServerConfig:
    """Runtime configuration for the translation practice web server."""

    root_dir: Path
    prompt_config: PromptConfig
    host: str = "127.0.0.1"
    port: int = 8000
    llmer_js_path: Path | None = None


def resolve_llmer_js(explicit_path: Path | None) -> Path | None:
    """Locate llmer.js from an explicit path, CWD, or the static directory."""
    if explicit_path is not None:
        resolved = explicit_path.expanduser().resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"llmer.js not found at: {resolved}")
        return resolved

    candidates = (
        Path.cwd() / "llmer.js",
        STATIC_DIR / "llmer.js",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None