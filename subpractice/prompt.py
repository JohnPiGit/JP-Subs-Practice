"""System prompt TOML loading and validation."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class PromptConfig:
    """Configuration and templates loaded from system_prompt.toml."""

    surrounding_before: int
    surrounding_after: int
    include_current_in_surrounding: bool
    stanza_template: str
    template: str

    def to_client_dict(self) -> dict[str, int | bool | str]:
        """Serialize prompt settings for client-side lazy evaluation."""
        return {
            "surroundingBefore": self.surrounding_before,
            "surroundingAfter": self.surrounding_after,
            "includeCurrentInSurrounding": self.include_current_in_surrounding,
            "stanzaTemplate": self.stanza_template,
            "template": self.template,
        }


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