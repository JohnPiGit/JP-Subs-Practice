"""Simplistic HTML rendering functions."""

from __future__ import annotations

import html
import json
from dataclasses import asdict

from .filesystem import Breadcrumb, DirectoryListing, EpisodeData
from .prompt import PromptConfig


def render_breadcrumbs(breadcrumbs: list[Breadcrumb], *, focusable: bool) -> str:
    """Render clickable root/dir/file breadcrumbs."""
    tab_attr = "" if focusable else ' tabindex="-1"'
    links = [
        f'<a href="{html.escape(crumb.url, quote=True)}"{tab_attr}>{html.escape(crumb.label)}</a>'
        for crumb in breadcrumbs
    ]
    return f'<nav class="breadcrumbs" aria-label="Path">{"/".join(links)}</nav>'


def render_layout(
    *,
    title: str,
    breadcrumbs: list[Breadcrumb],
    body_html: str,
    breadcrumbs_focusable: bool = True,
    extra_scripts: str = "",
    static_prefix: str = "/__static__",
) -> str:
    """Wrap page content with top and bottom breadcrumb navigation."""
    nav_html = render_breadcrumbs(breadcrumbs, focusable=breadcrumbs_focusable)
    css_url = f"{html.escape(static_prefix, quote=True)}/styles.css"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="{css_url}">
</head>
<body>
  <header class="path-bar path-bar-top">
    {nav_html}
  </header>
  <main class="content">
    {body_html}
  </main>
  <footer class="path-bar path-bar-bottom">
    {nav_html}
  </footer>
  {extra_scripts}
</body>
</html>
"""


def render_directory_page(
    breadcrumbs: list[Breadcrumb],
    listing: DirectoryListing,
    *,
    static_prefix: str = "/__static__",
) -> str:
    """Render a directory listing showing subdirectories and .json files."""
    dir_items = "".join(
        f'<li class="entry-dir"><a href="{html.escape(url, quote=True)}">{html.escape(name)}/</a></li>'
        for name, url in listing.subdirs
    )
    file_items = "".join(
        f'<li class="entry-json"><a href="{html.escape(url, quote=True)}">{html.escape(name)}</a></li>'
        for name, url in listing.json_files
    )

    if not dir_items and not file_items:
        list_html = '<p class="empty-msg">No directories or .json files found here.</p>'
    else:
        list_html = f'<ul class="dir-list">{dir_items}{file_items}</ul>'

    title = "/".join(crumb.label for crumb in breadcrumbs)
    return render_layout(
        title=title,
        breadcrumbs=breadcrumbs,
        body_html=list_html,
        breadcrumbs_focusable=True,
        static_prefix=static_prefix,
    )


def render_translation_row(index: int, japanese: str, translation: str) -> str:
    """Render a single subtitle row with spoiler bar and LLM question slot."""
    return f"""
    <section class="line-item" data-line-index="{index}">
      <div class="line-pair">
        <div class="japanese-cell">{html.escape(japanese)}</div>
        <div
          class="translation-cell"
          tabindex="0"
          role="button"
          aria-expanded="false"
          aria-label="Toggle translation {index + 1}"
        >{html.escape(translation)}</div>
      </div>
      <div class="llm-mount" data-line-index="{index}"></div>
    </section>
    """


def render_episode_data_script(episode: EpisodeData, prompt_config: PromptConfig) -> str:
    """Serialize episode content and prompt settings once for lazy JS evaluation."""
    payload = {
        "promptConfig": prompt_config.to_client_dict(),
        "summary": episode.summary,
        "translations": [asdict(line) for line in episode.translations],
    }
    safe_json = (
        json.dumps(payload, ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("<!--", "\\u003c!--")
    )
    return f'<script id="episode-data" type="application/json">{safe_json}</script>'


def render_episode_page(
    breadcrumbs: list[Breadcrumb],
    episode: EpisodeData,
    prompt_config: PromptConfig,
    *,
    static_prefix: str = "/__static__",
) -> str:
    """Render the translation practice page for a single .json file."""
    rows_html = "".join(
        render_translation_row(idx, line.japanese, line.translation)
        for idx, line in enumerate(episode.translations)
    )
    body_html = f"""
    <div id="config-mount"></div>
    <details class="summary-dropdown">
      <summary tabindex="-1">Episode Summary</summary>
      <p class="summary-text">{html.escape(episode.summary)}</p>
    </details>
    <div class="translations-list">
      {rows_html}
    </div>
    <div id="toast" class="hidden"></div>
    {render_episode_data_script(episode, prompt_config)}
    """
    safe_prefix = html.escape(static_prefix, quote=True)
    scripts = (
        f'<script src="{safe_prefix}/llmer.js"></script>\n'
        f'  <script src="{safe_prefix}/practice.js"></script>'
    )
    title = "/".join(crumb.label for crumb in breadcrumbs)
    return render_layout(
        title=title,
        breadcrumbs=breadcrumbs,
        body_html=body_html,
        breadcrumbs_focusable=False,
        extra_scripts=scripts,
        static_prefix=static_prefix,
    )


def render_error_page(
    status_code: int,
    message: str,
    *,
    static_prefix: str = "/__static__",
) -> str:
    """Render a minimal error page."""
    css_url = f"{html.escape(static_prefix, quote=True)}/styles.css"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Error {status_code}</title>
  <link rel="stylesheet" href="{css_url}">
</head>
<body>
  <main class="content">
    <h1>Error {status_code}</h1>
    <p>{html.escape(message)}</p>
    <p><a href="/">Return to root</a></p>
  </main>
</body>
</html>
"""