#!/usr/bin/env python
"""Start the local approval review UI on 127.0.0.1.

No credentials are printed. Set DATABASE_URL (or the repository default) and
optionally REVIEW_PORT; access the page at http://127.0.0.1:8765/.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from engine.approvals import ReviewService  # noqa: E402
from engine.review_ui import serve  # noqa: E402


def main() -> None:
    url = os.environ.get("DATABASE_URL", "postgresql://app:app@localhost:5433/app")
    port = int(os.environ.get("REVIEW_PORT", "8765"))
    serve(ReviewService(url), host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()