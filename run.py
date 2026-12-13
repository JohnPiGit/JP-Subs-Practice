"""Convenience script entry point (`python run.py /path/to/root`)."""

import sys

from subpractice.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))