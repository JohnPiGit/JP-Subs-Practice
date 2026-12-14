# SubPractice

https://johnpigit.github.io/JP-Subs-Practice/

A lightweight Python tool for practicing Japanese subtitle reading comprehension from nested directories of `.json` episode files, with per-line LLM question boxes powered by [LMMer](https://github.com/JohnPiGit/LMMer).

- **Keyboard-friendly practice:** Only translation spoiler bars are in the `Tab` order (`Tab` → `Enter` to toggle each line immediately).
- **Two modes:** Run a local dynamic server or build a completely static site for GitHub Pages.

---

## Requirements

- **Python 3.11+** (no third-party packages required; uses stdlib `tomllib` and `http.server`).
- `llmer.js` from [JohnPiGit/LMMer](https://github.com/JohnPiGit/LMMer) placed at `subpractice/static/llmer.js` (or passed via `--llmer-js`).

---

## Episode `.json` Format

Place `.json` files anywhere inside a root directory tree (empty directories and non-`.json` files are ignored when serving/building):

```json
{
  "summary": "English paragraph summarizing the episode.",
  "translations": [
    {
      "japanese": "Japanese stanza 1",
      "translation": "English translation 1"
    }
  ]
}
```

---

## Prompt Configuration (`system_prompt.toml`)

Edit `system_prompt.toml` at the repo root to customize the context window (`surrounding_before`, `surrounding_after`, `include_current_in_surrounding`), stanza formatting (`stanza_template`), and main prompt (`template`).

- Available `stanza_template` placeholders: `{line_number}`, `{japanese}`, `{translation}`
- Available `template` placeholders: `{summary}`, `{surrounding}`, `{current_stanza}`, `{current_japanese}`, `{current_translation}`, `{line_number}`, `{total_lines}`

Restart the local server (or rebuild the static site) after editing `system_prompt.toml`.

---

## Usage

### 1. Local Development Server

```bash
python run.py /path/to/episodes_root
```

Optional flags:

```bash
python -m subpractice /path/to/episodes_root --host 127.0.0.1 --port 8000 --llmer-js /path/to/llmer.js
```

Open `http://127.0.0.1:8000/` in your browser.

---

### 2. Building Static Pages Locally

Generate standalone HTML/CSS/JS pages into `./dist`:

```bash
python -m subpractice.build /path/to/episodes_root --out dist
```

Before writing anything to `dist/`, the builder:
1. Prunes directories that contain no `.json` files (directly or in subdirectories).
2. Warns and requires typing `yes` if any non-empty directory has `<= 50%` `.json` files (as a sanity check against targeting the wrong folder).
3. Prints the pruned directory tree (directories only, with `.json` counts) and requires a final typed `yes`.

To preview the static build locally:

```bash
python -m http.server -d dist 8000
```

---

### 3. Deploying to GitHub Pages

1. Ensure `dist/` is listed in `.gitignore` so generated HTML is not committed to `main`.
2. Enable GitHub Pages once in your repository:
   **Settings → Pages → Build and deployment → Source: Deploy from a branch → `gh-pages` / `/ (root)` → Save**.
3. Build first, then deploy the built directory to the orphan `gh-pages` branch:
   ```bash
   python -m subpractice.build /path/to/episodes_root --out dist
   ```

   ```bash
   ./deploy.sh
   ```
   *(Optionally pass a custom built directory to deploy: `./deploy.sh custom_dist`.)*