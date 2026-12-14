"""Static site generator with leak checks, pruning, and mandatory confirmation."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from .config import STATIC_DIR, resolve_llmer_js
from .filesystem import Breadcrumb, DirectoryListing, EpisodeData, load_episode_json
from .prompt import PromptConfig, find_prompt_toml, load_prompt_config
from .templates import render_directory_page, render_episode_page


@dataclass(frozen=True, slots=True)
class EpisodeFile:
    """Validated episode JSON ready to render."""

    name: str
    data: EpisodeData


@dataclass(frozen=True, slots=True)
class DirWarning:
    """Warning raised when a file-containing directory is <= 50% .json files."""

    rel_dir: str
    json_count: int
    non_json_files: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DirNode:
    """Pruned directory node containing at least one recursive episode JSON."""

    name: str
    rel_parts: tuple[str, ...]
    subdirs: tuple[DirNode, ...]
    episodes: tuple[EpisodeFile, ...]


def scan_directory(
    *,
    name: str,
    current_dir: Path,
    dir_parts: tuple[str, ...],
    root_resolved: Path,
) -> tuple[DirNode | None, list[DirWarning]]:
    """Scan a directory tree, validate JSONs, collect <=50% warnings, and prune empty branches."""
    json_count = 0
    non_json_files: list[str] = []
    episodes: list[EpisodeFile] = []
    subdirs: list[DirNode] = []
    warnings: list[DirWarning] = []

    entries = sorted(current_dir.iterdir(), key=lambda p: p.name.casefold())
    for entry in entries:
        if entry.name.startswith(".") or not entry.resolve().is_relative_to(root_resolved):
            continue

        if entry.is_dir():
            child_node, child_warnings = scan_directory(
                name=entry.name,
                current_dir=entry,
                dir_parts=(*dir_parts, entry.name),
                root_resolved=root_resolved,
            )
            warnings.extend(child_warnings)
            if child_node is not None:
                subdirs.append(child_node)
        elif entry.is_file():
            if entry.suffix.lower() == ".json":
                json_count += 1
                try:
                    data = load_episode_json(entry)
                except (OSError, json.JSONDecodeError, ValueError) as exc:
                    raise ValueError(f"Invalid episode JSON '{entry}': {exc}") from exc
                episodes.append(EpisodeFile(name=entry.name, data=data))
            else:
                non_json_files.append(entry.name)

    total_files = json_count + len(non_json_files)
    if total_files > 0 and json_count * 2 <= total_files:
        rel_dir = "/".join(dir_parts) if dir_parts else name
        warnings.append(
            DirWarning(
                rel_dir=rel_dir,
                json_count=json_count,
                non_json_files=tuple(non_json_files),
            )
        )

    if not subdirs and not episodes:
        return None, warnings

    node = DirNode(
        name=name,
        rel_parts=dir_parts,
        subdirs=tuple(subdirs),
        episodes=tuple(episodes),
    )
    return node, warnings


def count_tree(node: DirNode) -> tuple[int, int]:
    """Return (directory_count, episode_count) for a pruned DirNode tree."""
    dirs = 1
    episodes = len(node.episodes)
    for sub in node.subdirs:
        sub_dirs, sub_eps = count_tree(sub)
        dirs += sub_dirs
        episodes += sub_eps
    return dirs, episodes


def format_tree_lines(node: DirNode, prefix: str = "", *, is_root: bool = True) -> list[str]:
    """Render an ASCII tree preview of all directories and .json files to publish."""
    lines = [f"{node.name}/"] if is_root else []
    children: list[tuple[DirNode | EpisodeFile, bool]] = [
        *((sub, True) for sub in node.subdirs),
        *((ep, False) for ep in node.episodes),
    ]
    for idx, (child, is_dir) in enumerate(children):
        is_last = idx == len(children) - 1
        connector = "`-- " if is_last else "|-- "
        if is_dir:
            assert isinstance(child, DirNode)
            lines.append(f"{prefix}{connector}{child.name}/")
            child_prefix = prefix + ("    " if is_last else "|   ")
            lines.extend(format_tree_lines(child, child_prefix, is_root=False))
        else:
            assert isinstance(child, EpisodeFile)
            lines.append(f"{prefix}{connector}{child.name}")
    return lines


def require_yes(prompt: str) -> bool:
    """Require an exact typed 'yes' from stdin; cannot be bypassed."""
    try:
        answer = input(prompt)
    except EOFError:
        return False
    return answer.strip() == "yes"


def print_warnings(warnings: list[DirWarning]) -> None:
    """Display directories where <= 50% of files are .json."""
    print("\nWARNING: The following directories have <= 50% .json files.")
    print("(Non-.json files are NOT published, but this may mean you targeted the wrong root.)\n")
    for warn in warnings:
        total = warn.json_count + len(warn.non_json_files)
        print(f"  - {warn.rel_dir}/ ({warn.json_count}/{total} files are .json)")
        for fname in warn.non_json_files:
            print(f"      non-json: {fname}")
    print()


def build_static_breadcrumbs(
    root_name: str,
    dir_parts: tuple[str, ...],
    file_name: str | None = None,
) -> list[Breadcrumb]:
    """Build relative breadcrumbs from the current directory depth."""
    depth = len(dir_parts)
    crumbs = [Breadcrumb(label=root_name, url=("../" * depth) + "index.html")]
    for idx, part in enumerate(dir_parts):
        ups = depth - (idx + 1)
        crumbs.append(Breadcrumb(label=part, url=("../" * ups) + "index.html"))
    if file_name is not None:
        crumbs.append(Breadcrumb(label=file_name, url=f"{quote(file_name, safe='')}.html"))
    return crumbs


def listing_from_node(node: DirNode) -> DirectoryListing:
    """Create relative HTML links from a pruned DirNode."""
    subdirs = [(sub.name, f"{quote(sub.name, safe='')}/index.html") for sub in node.subdirs]
    json_files = [(ep.name, f"{quote(ep.name, safe='')}.html") for ep in node.episodes]
    return DirectoryListing(subdirs=subdirs, json_files=json_files)


def copy_static_assets(out_dir: Path, llmer_js_path: Path | None) -> None:
    """Copy CSS/JS into dist/assets/ and add .nojekyll."""
    assets_dir = out_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    for name in ("styles.css", "practice.js"):
        shutil.copy2(STATIC_DIR / name, assets_dir / name)
    if llmer_js_path is not None:
        shutil.copy2(llmer_js_path, assets_dir / "llmer.js")
    (out_dir / ".nojekyll").touch()


def write_dir_node(
    *,
    root_name: str,
    node: DirNode,
    out_dir: Path,
    prompt_config: PromptConfig,
) -> None:
    """Recursively write index.html and <episode>.json.html from a pruned DirNode."""
    depth = len(node.rel_parts)
    static_prefix = ("../" * depth) + "assets"
    out_subdir = out_dir.joinpath(*node.rel_parts) if node.rel_parts else out_dir
    out_subdir.mkdir(parents=True, exist_ok=True)

    dir_crumbs = build_static_breadcrumbs(root_name, node.rel_parts)
    listing = listing_from_node(node)
    (out_subdir / "index.html").write_text(
        render_directory_page(dir_crumbs, listing, static_prefix=static_prefix),
        encoding="utf-8",
    )

    for episode in node.episodes:
        ep_crumbs = build_static_breadcrumbs(root_name, node.rel_parts, file_name=episode.name)
        ep_html = render_episode_page(
            ep_crumbs,
            episode.data,
            prompt_config,
            static_prefix=static_prefix,
        )
        (out_subdir / f"{episode.name}.html").write_text(ep_html, encoding="utf-8")

    for sub in node.subdirs:
        write_dir_node(
            root_name=root_name,
            node=sub,
            out_dir=out_dir,
            prompt_config=prompt_config,
        )


def write_site(
    root_node: DirNode,
    out_dir: Path,
    prompt_config: PromptConfig,
    llmer_js_path: Path | None,
) -> None:
    """Write the full static site into `out_dir`."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    copy_static_assets(out_dir, llmer_js_path)
    write_dir_node(
        root_name=root_node.name,
        node=root_node,
        out_dir=out_dir,
        prompt_config=prompt_config,
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build static HTML pages from episode .json files.")
    parser.add_argument("root", type=Path, help="Path to the root directory of .json episodes.")
    parser.add_argument("--out", type=Path, default=Path("dist"), help="Output directory (default: dist).")
    parser.add_argument("--llmer-js", type=Path, default=None, help="Optional explicit path to llmer.js.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    root_dir = args.root.expanduser().resolve()
    if not root_dir.is_dir():
        print(f"Error: root path is not a directory: {root_dir}", file=sys.stderr)
        return 1

    out_dir = args.out.expanduser().resolve()
    try:
        llmer_path = resolve_llmer_js(args.llmer_js)
        prompt_config = load_prompt_config(find_prompt_toml())
        root_name = root_dir.name or "episodes"
        root_node, warnings = scan_directory(
            name=root_name,
            current_dir=root_dir,
            dir_parts=(),
            root_resolved=root_dir,
        )
    except (FileNotFoundError, tomllib.TOMLDecodeError, ValueError) as exc:
        print(f"Build error: {exc}", file=sys.stderr)
        return 1

    if warnings:
        print_warnings(warnings)
        if not require_yes("Type 'yes' to continue past the warnings above: "):
            print("Aborted.")
            return 1

    if root_node is None:
        print(f"No valid .json episode files found under {root_dir}. Nothing to build.")
        return 1

    dir_count, ep_count = count_tree(root_node)
    print("\nPages to be generated:")
    print("\n".join(format_tree_lines(root_node)))
    print(f"\nRoot breadcrumb: '{root_node.name}' | Directories: {dir_count} | Episodes: {ep_count}")
    print(f"Output directory: {out_dir}")
    if llmer_path is None:
        print("Notice: llmer.js not found; LLM boxes will show a missing-llmer notice.")

    if not require_yes("\nType 'yes' to build the static site: "):
        print("Aborted.")
        return 1

    write_site(root_node, out_dir, prompt_config, llmer_path)
    print(f"Built {ep_count} episode page(s) into {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))