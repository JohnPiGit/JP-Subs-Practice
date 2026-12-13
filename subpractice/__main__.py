"""Module execution entry point (`python -m subpractice`)."""

import sys

from .cli import main

raise SystemExit(main(sys.argv[1:]))