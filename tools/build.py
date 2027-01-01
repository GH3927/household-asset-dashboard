"""Build the dashboard: combine src/, docs/ and config.json into one HTML file.

Usage (py311 env):
    python tools/build.py          # build
    python tools/build.py --open   # build, then open it in the default browser
"""
from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
GUIDE = ROOT / "docs" / "banksalad-export.svg"
CONFIG = ROOT / "config.json"
# The browser keys saved data to this file's location, so keep the name.
OUTPUT = ROOT / "내 자산 대시보드.html"
DEFAULTS: dict[str, list[str]] = {"exclude_names": [], "exclude_mortgage_owners": []}


def load_config(path: Path = CONFIG) -> dict[str, list[str]]:
    """Read config.json; fall back to empty lists when it does not exist."""
    if not path.exists():
        print(f"참고: {path.name}이 없어 기본 제외 항목 없이 만듭니다. (config.example.json 참고)")
        return dict(DEFAULTS)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    unknown = set(data) - set(DEFAULTS)
    if unknown:
        raise SystemExit(f"{path.name}에 모르는 항목이 있습니다: {', '.join(sorted(unknown))}")
    config = {**DEFAULTS, **data}
    for key, value in config.items():
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise SystemExit(f"{path.name}의 {key}는 문자열 목록이어야 합니다.")
    return config


def fill(text: str, name: str, value: str) -> str:
    """Replace the {{name}} placeholder, which must appear exactly once."""
    mark = "{{" + name + "}}"
    if text.count(mark) != 1:
        raise SystemExit(f"{mark} 자리가 정확히 하나여야 합니다 (현재 {text.count(mark)}개).")
    return text.replace(mark, value)


def read(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def build(config: dict[str, list[str]]) -> str:
    # "<" is escaped so that a config value can never close the <script> tag.
    config_js = json.dumps(config, ensure_ascii=False).replace("<", "\\u003c")
    app = fill(read(SRC / "app.js"), "CONFIG", config_js)
    html = fill(read(SRC / "index.html"), "APP_JS", app)
    guide = base64.b64encode(read(GUIDE).encode("utf-8")).decode("ascii")
    html = fill(html, "EXPORT_GUIDE", guide)
    return fill(html, "XLSX_JS", read(SRC / "vendor" / "xlsx.js"))


def main() -> None:
    parser = argparse.ArgumentParser(description="대시보드 HTML을 만듭니다.")
    parser.add_argument("--open", action="store_true", help="만든 뒤 브라우저로 엽니다")
    args = parser.parse_args()

    data = build(load_config()).encode("utf-8")
    temp = OUTPUT.with_suffix(".tmp")
    temp.write_bytes(data)
    temp.replace(OUTPUT)
    print(f"만들었습니다: {OUTPUT} ({len(data):,} bytes)")
    if args.open:
        os.startfile(OUTPUT)


if __name__ == "__main__":
    main()
