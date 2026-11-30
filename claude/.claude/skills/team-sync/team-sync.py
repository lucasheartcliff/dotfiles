#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml>=6"]
# ///
"""Entry point for the team-sync skill (see README.md)."""

import sys

from team_sync.cli import main

if __name__ == "__main__":
    sys.exit(main())
