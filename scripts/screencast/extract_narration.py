"""Extract the blockquote narration from docs/screencast.md to JSON."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    text = (ROOT / "docs" / "screencast.md").read_text(encoding="utf-8")
    blocks = re.findall(r"(?m)^> (.*(?:\n^> .*)*)", text)
    sections = [
        " ".join(re.sub(r"^> ", "", line) for line in block.splitlines())
        for block in blocks
    ]
    if len(sections) != 8:
        raise SystemExit(f"expected 8 narration sections, found {len(sections)}")
    out = ROOT / ".harness" / "screencast" / "narration.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(sections, indent=2), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()