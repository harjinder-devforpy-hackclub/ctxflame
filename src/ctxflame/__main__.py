"""Allow running `python -m ctxflame`."""

from __future__ import annotations

import sys

from ctxflame.cli import main

if __name__ == "__main__":
    sys.exit(main())
