"""Convenience wrapper for ``edge_agent.src.main replay``."""

import sys

from edge_agent.src.main import main


if __name__ == "__main__":
    raise SystemExit(main(["replay", *sys.argv[1:]]))
