"""`python -m soc.eval` entrypoint."""

from __future__ import annotations

import sys

from soc.eval.cli import main

if __name__ == "__main__":
    sys.exit(main())
