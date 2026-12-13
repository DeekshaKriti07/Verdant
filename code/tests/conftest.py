"""Let `python -m pytest code/tests` import the code/ packages without PYTHONPATH."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
