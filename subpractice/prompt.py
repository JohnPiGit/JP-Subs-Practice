"""System prompt TOML loading and per-line template rendering."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .filesystem import EpisodeData, TranslationLine


@dataclass(frozen=True, slots=True)
class PromptConfig:
    """Configuration and templates loaded from system_prompt.toml."""

    surrounding_before: int
    surrounding_after: int
    include_current_in_surrounding: bool
    stanza_template: str
    template: str


def find_prompt_toml() -> Path:
    """Locate system_prompt.toml in CWD or the project root."""
    candidates = (
        Path.cwd() / "system_prompt.toml",
        Path(__file__).resolve().parent.parent / "system_prompt.toml",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError("system_prompt.toml not found in CWD or project root.")


def _require_non_negative_int(data: dict, key: str) -> int:
    value = data.get(key)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"'{key}' in system_prompt.toml must be a non-negative integer.")
    return value


def _require_bool(data: dict, key: str) -> bool:
    value = data.get(key)
    if not isinstance(value, bool):
        raise ValueError(f"'{key}' in system_prompt.toml must be a boolean.")
    return value


def _require_str(data: dict, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str):
        raise ValueError(f"'{key}' in system_prompt.toml must be a string.")
    return value


def load_prompt_config(toml_path: Path) -> PromptConfig:
    """Parse and validate system_prompt.toml."""
    with toml_path.open("rb") as fh:
        raw = tomllib.load(fh)

    return PromptConfig(
        surrounding_before=_require_non_negative_int(raw, "surrounding_before"),
        surrounding_after=_require_non_negative_int(raw, "surrounding_after"),
        include_current_in_surrounding=_require_bool(raw, "include_current_in_surrounding"),
        stanza_template=_require_str(raw, "stanza_template"),
        template=_require_str(raw, "template"),
    )


def render_placeholders(template: str, values: dict[str, str]) -> str:
    """Substitute known `{key}` tokens in a single pass without touching other braces."""
    if not values:
        return template
    pattern = re.compile("|".join(re.escape(f"{{{key}}}") for key in values))
    return pattern.sub(lambda match: values[match.group(0)[1:-1]], template)


def format_stanza(config: PromptConfig, line: TranslationLine, line_number: int) -> str:
    """Format a single stanza using `stanza_template`."""
    return render_placeholders(
        config.stanza_template,
        {
            "line_number": str(line_number),
            "japanese": line.japanese,
            "translation": line.translation,
        },
    )


def build_surrounding_text(
    config: PromptConfig,
    lines: list[TranslationLine],
    index: int,
) -> str:
    """Format the +-window of stanzas around `index`."""
    start = max(0, index - config.surrounding_before)
    end = index + config.surrounding_after + 1

    parts: list[str] = []
    for offset, line in enumerate(lines[start:end]):
        pos = start + offset
        if pos == index and not config.include_current_in_surrounding:
            continue
        parts.append(format_stanza(config, line, pos + 1))
    return "\n\n".join(parts)


def build_line_prompt(config: PromptConfig, episode: EpisodeData, index: int) -> str:
    """Render the full system prompt for a single subtitle index."""
    current = episode.translations[index]
    return render_placeholders(
        config.template,
        {
            "summary": episode.summary,
            "surrounding": build_surrounding_text(config, episode.translations, index),
            "current_stanza": format_stanza(config, current, index + 1),
            "current_japanese": current.japanese,
            "current_translation": current.translation,
            "line_number": str(index + 1),
            "total_lines": str(len(episode.translations)),
        },
    )


def build_episode_prompts(config: PromptConfig, episode: EpisodeData) -> list[str]:
    """Render system prompts for every stanza in an episode."""
    return [
        build_line_prompt(config, episode, idx)
        for idx in range(len(episode.translations))
    ]