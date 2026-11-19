"""Control center entry point:

    python control.py [--no-autostart]
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure apps/api is available on sys.path
_API_DIR = Path(__file__).resolve().parent / "apps" / "api"
if _API_DIR.exists() and str(_API_DIR) not in sys.path:
    sys.path.insert(0, str(_API_DIR))

from velarbot.control_center import run

if __name__ == "__main__":
    run()
