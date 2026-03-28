#!/usr/bin/env python3
"""
OASIS Social Simulation Lab — Demo Script (scripts/demo.py)

Thin wrapper that adds the project root to sys.path and delegates to demo.py.

Usage:
    python scripts/demo.py
    python scripts/demo.py --scenario crisis_communication --agents 30
"""
from __future__ import annotations

import os
import sys

# Ensure project root is on path regardless of where we're called from
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

from demo import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
