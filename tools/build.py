"""Build the dashboard: combine src/ and docs/ into one HTML file.

Usage (py311 env):
    python tools/build.py          # build
    python tools/build.py --open   # build, then open it in the default browser
"""
from __future__ import annotations

import argparse
import base64
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
GUIDE = ROOT / "docs" / "banksalad-export.png"
# The browser keys saved data to this file's location, so keep the name.
OUTPUT = ROOT / "내 자산 대시보드.html"


def fill(text: str, name: str, value: str) -> str:
    """Replace the {{name}} placeholder, which must appear exactly once."""
    mark = "{{" + name + "}}"
    if text.count(mark) != 1:
        raise SystemExit(f"{mark} 자리가 정확히 하나여야 합니다 (현재 {text.count(mark)}개).")
    return text.replace(mark, value)


def read(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def build() -> str:
    html = fill(read(SRC / "index.html"), "APP_JS", read(SRC / "app.js"))
    guide = base64.b64encode(GUIDE.read_bytes()).decode("ascii")
    html = fill(html, "EXPORT_GUIDE", guide)
    return fill(html, "XLSX_JS", read(SRC / "vendor" / "xlsx.js"))


def main() -> None:
    parser = argparse.ArgumentParser(description="대시보드 HTML을 만듭니다.")
    parser.add_argument("--open", action="store_true", help="만든 뒤 브라우저로 엽니다")
    args = parser.parse_args()

    data = build().encode("utf-8")
    temp = OUTPUT.with_suffix(".tmp")
    temp.write_bytes(data)
    temp.replace(OUTPUT)
    print(f"만들었습니다: {OUTPUT} ({len(data):,} bytes)")
    if args.open:
        os.startfile(OUTPUT)


if __name__ == "__main__":
    main()
