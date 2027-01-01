"""Open each bank site and copy the files you download into the 받은파일 folder.

You sign in and download by yourself. This script never handles IDs, passwords
or certificates, and never sends anything over the network.

Usage (py311 env, Windows):
    python tools/collect.py
    python tools/collect.py --no-open --watch D:\\Downloads
"""
from __future__ import annotations

import argparse
import msvcrt
import os
import shutil
import time
import webbrowser
import winreg
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "받은파일"
DASHBOARD = ROOT / "내 자산 대시보드.html"
EXTENSIONS = {".xls", ".xlsx", ".csv"}
SHELL_FOLDERS = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"


class Site(NamedTuple):
    name: str
    url: str
    help: str


SITES = [
    Site("우리은행", "https://www.wooribank.com",
         "개인뱅킹 로그인 > 조회 > 거래내역조회 > 기간 선택 > 엑셀 저장"),
    Site("카카오뱅크", "https://www.kakaobank.com",
         "휴대폰 앱: 계좌 > 거래내역 > 엑셀 파일을 이메일로 보내기. 그 다음 PC 메일에서 첨부파일을 저장하세요."),
    Site("삼성증권", "https://www.samsungpop.com",
         "홈페이지 또는 POP HTS [4205] 종합잔고 > 종목별 잔고를 엑셀로 저장"),
]


def default_folders() -> list[Path]:
    """Downloads, Desktop and Documents, following any OneDrive redirection."""
    names = {
        "{374DE290-123F-4565-9164-39C4925E467B}": "Downloads",
        "Desktop": "Desktop",
        "Personal": "Documents",
    }
    folders = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SHELL_FOLDERS) as key:
        for value, fallback in names.items():
            try:
                folders.append(Path(os.path.expandvars(winreg.QueryValueEx(key, value)[0])))
            except FileNotFoundError:
                folders.append(Path.home() / fallback)
    return folders


def snapshot(folders: list[Path]) -> dict[Path, tuple[int, int]]:
    """Map each spreadsheet in the folders to its (size, modified time)."""
    found = {}
    for folder in folders:
        for path in folder.iterdir():
            if path.suffix.lower() not in EXTENSIONS or path.name.startswith("~$"):
                continue
            try:
                if path.is_file():
                    stat = path.stat()
                    found[path] = (stat.st_size, stat.st_mtime_ns)
            except OSError:
                continue  # removed or renamed while we were looking
    return found


def is_ready(path: Path) -> bool:
    """True when the file has content and can be opened."""
    try:
        with path.open("rb") as file:
            return bool(file.read(1))
    except OSError:
        return False


def copy_in(path: Path, site: Site, dest: Path = DEST) -> Path:
    """Copy without ever overwriting an existing file."""
    dest.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    number = 1
    while (target := dest / f"{site.name}_{stamp}_{number}{path.suffix.lower()}").exists():
        number += 1
    return Path(shutil.copy2(path, target))


def said_no(prompt: str) -> bool:
    return input(prompt).strip().lower().startswith(("n", "ㅜ"))


def enter_pressed() -> bool:
    pressed = False
    while msvcrt.kbhit():
        pressed = msvcrt.getwch() == "\r" or pressed
    return pressed


def collect(site: Site, folders: list[Path], open_site: bool) -> int:
    """Watch the folders until Enter is pressed; return how many files were copied."""
    seen = snapshot(folders)
    if open_site:
        webbrowser.open(site.url)
    print("직접 로그인해서 파일을 저장하세요. 저장되면 자동으로 알아챕니다.")
    print("계좌가 여러 개면 이어서 받으면 됩니다. 이 은행이 끝나면 이 창에서 Enter를 누르세요.")
    copied = 0
    previous: dict[Path, tuple[int, int]] = {}
    while not enter_pressed():
        current = snapshot(folders)
        for path, state in current.items():
            # Handle a file only after two identical checks: the download has finished.
            if seen.get(path) == state or previous.get(path) != state or not is_ready(path):
                continue
            seen[path] = state
            if said_no(f"  찾음: {path.name}  - {site.name} 파일이 맞으면 Enter, 아니면 N: "):
                continue
            try:
                copy_in(path, site)
            except OSError as error:
                print(f"  복사하지 못했습니다: {error}")
            else:
                copied += 1
                print("  받은파일 폴더에 넣었습니다.")
        previous = current
        time.sleep(0.7)
    return copied


def main() -> None:
    parser = argparse.ArgumentParser(description="은행·증권사에서 내려받은 파일을 모읍니다.")
    parser.add_argument("--watch", nargs="+", type=Path, help="살펴볼 폴더 (기본: 다운로드, 바탕 화면, 문서)")
    parser.add_argument("--no-open", action="store_true", help="사이트와 대시보드를 열지 않습니다")
    args = parser.parse_args()

    folders = [f for f in dict.fromkeys(args.watch or default_folders()) if f.is_dir()]
    if not folders:
        raise SystemExit("살펴볼 폴더가 없습니다.")
    total = 0
    for site in SITES:
        print(f"\n==== {site.name} ====\n{site.help}")
        if said_no("시작하려면 Enter, 건너뛰려면 N: "):
            continue
        total += collect(site, folders, not args.no_open)
    print(f"\n파일 {total}개를 모았습니다. 받은파일 폴더의 파일을 대시보드 화면에 끌어다 놓으세요.")
    if not args.no_open and DASHBOARD.exists():
        os.startfile(DASHBOARD)


if __name__ == "__main__":
    main()
