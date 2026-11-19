"""Control center entry point - run THIS instead of main.py:

    python control.py [--no-autostart]
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure this directory is in sys.path
_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.control_center import run

if __name__ == "__main__":
    run()
