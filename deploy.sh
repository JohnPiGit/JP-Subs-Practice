#!/usr/bin/env bash
set -euo pipefail

if [[ $# -gt 1 ]]; then
  echo "Usage: $0 [out_dir]" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ $# -eq 1 ]]; then
  OUT_DIR="$(cd "$1" 2>/dev/null && pwd || printf '%s' "$1")"
else
  OUT_DIR="$SCRIPT_DIR/dist"
fi

cd "$SCRIPT_DIR"

if [[ ! -d "$OUT_DIR" || ! -f "$OUT_DIR/index.html" ]]; then
  echo "Error: '$OUT_DIR' does not look like a built site (missing index.html)." >&2
  echo "Run 'python -m subpractice.build <episodes_root> --out dist' first." >&2
  exit 1
fi

REMOTE_URL="$(git remote get-url origin)"

if ! git check-ignore -q "$OUT_DIR" 2>/dev/null; then
  echo "Warning: '$OUT_DIR' is not in .gitignore (your main branch may show it as untracked)."
fi

git -C "$OUT_DIR" init -b gh-pages
git -C "$OUT_DIR" add -A
git -C "$OUT_DIR" commit -m "Deploy static site"
git -C "$OUT_DIR" push -f "$REMOTE_URL" gh-pages
rm -rf "$OUT_DIR/.git"

echo "Deployed '$OUT_DIR' to gh-pages ($REMOTE_URL)"