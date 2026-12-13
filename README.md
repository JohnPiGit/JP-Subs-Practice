# SubPractice

A lightweight Python web server for practicing Japanese subtitle translations from nested directories of `.json` files.

## Setup

1. Place `llmer.js` from [JohnPiGit/LMMer](https://github.com/JohnPiGit/LMMer) into `subpractice/static/llmer.js` (or pass `--llmer-js /path/to/llmer.js` at runtime).
2. Run with Python 3.10+ (no third-party packages required):

```bash
python run.py /path/to/episodes_root
```

Or via module execution:

```bash
python -m subpractice /path/to/episodes_root --port 8000
```

Then open `http://127.0.0.1:8000/` in your browser.