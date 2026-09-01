#!/usr/bin/env python3
"""Inventory and load FAERS/AEMS ASCII extracts into a PostgreSQL staging schema.

Thin entry point. The logic lives in src/faers_glp1/staging.py so it can be
unit-tested; this file exists to keep the documented CLI stable.

Usage:
    # 1. Inventory first - no database needed
    python 02_load_staging.py --src data/raw --dry-run

    # 2. Then load
    export PGDSN="postgresql://user:pass@localhost:5432/faers"
    python 02_load_staging.py --src data/raw --schema faers_raw
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from faers_glp1.staging import main

if __name__ == "__main__":
    sys.exit(main())
