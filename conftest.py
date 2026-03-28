"""Root conftest.py — ensures project root is importable by pytest."""
import sys
from pathlib import Path

# Make sure the project root is always on sys.path
_root = str(Path(__file__).parent)
if _root not in sys.path:
    sys.path.insert(0, _root)
