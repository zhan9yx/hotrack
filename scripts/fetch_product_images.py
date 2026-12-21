#!/usr/bin/env python3
"""Backward-compatible wrapper delegating to `scripts/fetch_real_photos.py`."""

from fetch_real_photos import main

if __name__ == "__main__":
    raise SystemExit(main())
