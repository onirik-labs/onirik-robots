"""Readers and rules shared by the generators in tools/."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# hardware/cad is source code outside tools/, so scripts started as tools/x.py need the repo root to import it
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
