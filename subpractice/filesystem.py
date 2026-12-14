"""Safe filesystem traversal, breadcrumbs, and episode JSON loading."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, unquote

_NAT_SPLIT_RE = re.compile(r"(\d+)")


def natural_sort_key(path: Path) -> tuple[tuple[int, int | str], ...]:
    """Return a sort key comparing embedded numbers numerically and text case-insensitively."""
    parts: list[tuple[int, int | str]] = []
    for chunk in _NAT_SPLIT_RE.split(path.name):
        if not chunk:
            continue
        if chunk.isdigit():
            parts.append((0, int(chunk)))
            parts.append((1, chunk))  # deterministic tie-break (e.g. '01' before '1')
        else:
            parts.append((1, chunk.casefold()))
    return tuple(parts)

@dataclass(frozen=True, slots=True)
class Breadcrumb:
    """Single clickable segment in a root-relative path bar."""

    label: str
    url: str


@dataclass(frozen=True, slots=True)
class DirectoryListing:
    """Filtered contents of a browsed directory."""

    subdirs: list[tuple[str, str]]
    json_files: list[tuple[str, str]]


@dataclass(frozen=True, slots=True)
class TranslationLine:
    """Single Japanese stanza and its English translation."""

    japanese: str
    translation: str


@dataclass(frozen=True, slots=True)
class EpisodeData:
    """Parsed episode summary and subtitle translation lines."""

    summary: str
    translations: list[TranslationLine]


def parse_relative_parts(raw_path: str) -> tuple[str, ...]:
    """Decode a URL subpath into validated relative path segments."""
    cleaned = raw_path.strip("/")
    if not cleaned:
        return ()

    parts: list[str] = []
    for segment in cleaned.split("/"):
        decoded = unquote(segment)
        if decoded in ("", ".", "..") or "/" in decoded or "\\" in decoded:
            raise ValueError(f"Invalid path segment: {segment!r}")
        parts.append(decoded)
    return tuple(parts)


def resolve_safe_path(root_dir: Path, parts: tuple[str, ...]) -> Path:
    """Resolve relative segments under root_dir, blocking path traversal."""
    root_resolved = root_dir.resolve()
    target = (root_resolved.joinpath(*parts) if parts else root_resolved).resolve()
    if not target.is_relative_to(root_resolved):
        raise PermissionError("Path escapes the configured root directory.")
    return target


def build_browse_url(parts: tuple[str, ...]) -> str:
    """Build an encoded browse URL for root-relative path segments."""
    if not parts:
        return "/"
    return "/browse/" + "/".join(quote(part, safe="") for part in parts)


def build_breadcrumbs(root_name: str, parts: tuple[str, ...]) -> list[Breadcrumb]:
    """Create clickable breadcrumbs starting from the root directory name."""
    crumbs = [Breadcrumb(label=root_name, url="/")]
    for idx in range(1, len(parts) + 1):
        sub_parts = parts[:idx]
        crumbs.append(
            Breadcrumb(
                label=parts[idx - 1],
                url=build_browse_url(sub_parts),
            )
        )
    return crumbs


def list_directory(target_dir: Path, current_parts: tuple[str, ...]) -> DirectoryListing:
    """List non-hidden subdirectories and .json files sorted alphabetically."""
    subdirs: list[tuple[str, str]] = []
    json_files: list[tuple[str, str]] = []

    entries = sorted(target_dir.iterdir(), key=natural_sort_key)
    for entry in entries:
        if entry.name.startswith("."):
            continue
        entry_url = build_browse_url((*current_parts, entry.name))
        if entry.is_dir():
            subdirs.append((entry.name, entry_url))
        elif entry.is_file() and entry.suffix.lower() == ".json":
            json_files.append((entry.name, entry_url))

    return DirectoryListing(subdirs=subdirs, json_files=json_files)


def load_episode_json(json_path: Path) -> EpisodeData:
    """Read and validate an episode subtitle JSON file."""
    with json_path.open("r", encoding="utf-8") as fh:
        raw = json.load(fh)

    if not isinstance(raw, dict):
        raise ValueError("Episode JSON root must be an object.")

    summary = raw.get("summary")
    raw_translations = raw.get("translations")
    if not isinstance(summary, str) or not isinstance(raw_translations, list):
        raise ValueError("Episode JSON must contain string 'summary' and list 'translations'.")

    lines: list[TranslationLine] = []
    for idx, item in enumerate(raw_translations):
        if not isinstance(item, dict):
            raise ValueError(f"Translation entry {idx} must be an object.")
        japanese = item.get("japanese")
        translation = item.get("translation")
        if not isinstance(japanese, str) or not isinstance(translation, str):
            raise ValueError(f"Translation entry {idx} must have string 'japanese' and 'translation'.")
        lines.append(TranslationLine(japanese=japanese, translation=translation))

    return EpisodeData(summary=summary, translations=lines)