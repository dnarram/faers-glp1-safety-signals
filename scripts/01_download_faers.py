#!/usr/bin/env python3
"""Download and extract FAERS/AEMS quarterly ASCII data extracts.

Thin entry point. The logic lives in src/faers_glp1/download.py so it can be
unit-tested; this file exists to keep the documented CLI stable.

Usage:
    python 01_download_faers.py --start 2021q1 --end 2025q4 --out data/raw
    python 01_download_faers.py --start 2021q1 --end 2025q4 --out data/raw --keep-zip
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from faers_glp1.download import main

if __name__ == "__main__":
    sys.exit(main())
