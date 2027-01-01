"""Fetch market prices for the investments listed in the BankSalad Excel files.

Usage (py311 env):
    python tools/prices.py            # fetch once
    python tools/prices.py --watch    # keep fetching every 60 seconds (Ctrl+C stops)

Only product names and ticker codes are sent (Naver Finance,
Yahoo Finance, FunETF).
Amounts and people's names never leave this computer. The result is written to
banksalad/<person>/prices.json, which the dashboard reads.
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "banksalad"
RECORD = "dashboard-data.json"
OUTPUT = "prices.json"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
KST = timezone(timedelta(hours=9))
KR_CODE = re.compile(r"\d[0-9A-Z]{5}")
FUND_CODE = re.compile(r"K[0-9A-Z]{11}")
CODE = re.compile(r"[0-9A-Z][0-9A-Z.\-]{0,11}")
NATIONS = {"KOR": "KR", "USA": "US"}  # markets with a price source


def get(url: str) -> str:
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json, */*"}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read().decode("utf-8", "replace")


def plain(name: str) -> str:
    """Same rule as pn() in src/app.js: ignore spaces, case and a (2) suffix."""
    return re.sub(r"\s", "", re.sub(r" \(\d+\)$", "", name)).upper()


def product_names(path: Path) -> list[str]:
    """Product names in the investment section of a BankSalad file."""
    with zipfile.ZipFile(path) as book:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in book.namelist():
            root = ET.fromstring(book.read("xl/sharedStrings.xml"))
            shared = ["".join(t.text or "" for t in s.iter(NS + "t")) for s in root]
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
    names: list[str] = []
    column = ""
    for row in sheet.iter(NS + "row"):
        cells: dict[str, str] = {}
        for cell in row.iter(NS + "c"):
            value = cell.find(NS + "v")
            if cell.get("t") == "s" and value is not None:
                text = shared[int(value.text or 0)]
            else:
                text = "".join(cell.itertext())
            cells[re.sub(r"\d", "", cell.get("r", ""))] = text.strip()
        heads = {text: key for key, text in cells.items()}
        if "상품명" in heads and "평가금액" in heads:
            column = heads["상품명"]
        elif column and "총계" in heads:
            break
        elif column and cells.get(column):
            names.append(cells[column])
    return names


def user_codes(folder: Path) -> dict[str, str]:
    """Codes the user chose in the dashboard, by product name. "-" means no price."""
    try:
        record = json.loads((folder / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    codes: dict[str, str] = {}
    for key, edit in (record.get("itemEdits") or {}).items():
        code = str(edit.get("code") or "").strip().upper() if isinstance(edit, dict) else ""
        if code == "-" or CODE.fullmatch(code):
            codes[plain(re.sub(r"#\d+$", "", key.split("|")[-1]))] = code
    return codes


def search(text: str) -> list[dict[str, str]]:
    query = urllib.parse.urlencode({"q": text, "target": "stock,etf,fund"})
    items = json.loads(get(f"https://ac.stock.naver.com/ac?{query}")).get("items", [])
    return [
        {"code": str(i["code"]).replace(" ", "."), "name": str(i["name"]), "nation": NATIONS.get(i["nationCode"], "KR")}
        for i in items
        if i.get("nationCode") in NATIONS or i.get("category") == "fund"
    ]


def find_code(name: str) -> tuple[str | None, list[dict[str, str]]]:
    """Look up a code by name. Only an exact name match is used.

    Otherwise return similar products for the user to choose from, dropping
    words from the end of the name until something turns up.
    """
    words = re.sub(r"[(\[].*?[)\]]", " ", name).split()
    queries = [name] + [" ".join(words[:n]) for n in range(len(words), max(0, len(words) - 4), -1)]
    for query in dict.fromkeys(q for q in queries if len(q) > 1):
        found = search(query)
        for item in found:
            same = plain(item["name"]) == plain(name)
            # Fund classes are written both as "Ce" and "C-e".
            if FUND_CODE.fullmatch(item["code"]):
                same = plain(item["name"]).replace("-", "") == plain(name).replace("-", "")
            if same:
                return item["code"], []
        if found:
            return None, found[:6]
    return None, []


def korean_quote(code: str, start: date) -> dict[str, Any]:
    now = json.loads(get(f"https://polling.finance.naver.com/api/realtime/domestic/stock/{code}"))["datas"][0]
    span = f"startTime={start:%Y%m%d}&endTime={date.today():%Y%m%d}"
    rows = get(f"https://api.finance.naver.com/siseJson.naver?symbol={code}&requestType=1&{span}&timeframe=day")
    days = {
        f"{d[:4]}-{d[4:6]}-{d[6:]}": float(close)
        for d, close in re.findall(r'\["(\d{8})",\s*[\d.]+,\s*[\d.]+,\s*[\d.]+,\s*([\d.]+)', rows)
    }
    return {
        "name": now["stockName"],
        "nation": "KR",
        "price": float(now["closePriceRaw"]),
        "change": float(now["fluctuationsRatioRaw"]),
        "time": now["localTradedAt"][:16].replace("T", " "),
        "days": days,
    }


fund_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def fund_quote(code: str) -> dict[str, Any]:
    """Daily base prices of a Korean fund. Only the last month is available.

    Base prices change once a day, so --watch asks again only every hour.
    """
    if code in fund_cache and time.monotonic() - fund_cache[code][0] < 3600:
        return fund_cache[code][1]
    days: dict[str, float] = {}
    end = date.today() + timedelta(days=1)
    query = urllib.parse.urlencode({"fundCd": code, "schNavMode": "T", "gijunYmd": f"{end:%Y%m%d}"})
    for row in json.loads(get(f"https://www.funetf.co.kr/api/public/product/view/fundnav?{query}")):
        d = row["gijunYmd"]
        days[f"{d[:4]}-{d[4:6]}-{d[6:]}"] = float(row["gijunGa"])
    ordered = sorted(days)
    price = days[ordered[-1]]
    before = days[ordered[-2]] if len(ordered) > 1 else price
    quote = {
        "name": next((i["name"] for i in search(code) if i["code"] == code), code),
        "nation": "KR",
        "price": price,
        "change": round((price / before - 1) * 100, 2),
        "time": ordered[-1],
        "days": days,
    }
    fund_cache[code] = (time.monotonic(), quote)
    return quote


def yahoo(symbol: str) -> tuple[dict[str, Any], dict[str, float]]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?range=6mo&interval=1d"
    result = json.loads(get(url))["chart"]["result"][0]
    offset = result["meta"].get("gmtoffset", 0)
    closes = result["indicators"]["quote"][0]["close"]
    days = {
        datetime.fromtimestamp(stamp + offset, timezone.utc).date().isoformat(): close
        for stamp, close in zip(result["timestamp"], closes)
        if close is not None
    }
    return result["meta"], days


def us_quote(code: str) -> dict[str, Any]:
    """US price converted to won, each day with that day's exchange rate."""
    meta, closes = yahoo(code.replace(".", "-"))  # BRK.B is BRK-B on Yahoo
    if meta.get("currency") != "USD":
        raise ValueError("원화나 달러로 거래되는 종목이 아닙니다")
    fx_meta, fx = yahoo("KRW=X")
    days: dict[str, float] = {}
    for day, close in closes.items():
        rates = [fx[d] for d in sorted(fx) if d <= day]
        if rates:
            days[day] = round(close * rates[-1], 2)
    ordered = [closes[d] for d in sorted(closes)]
    price = float(meta["regularMarketPrice"])
    return {
        "name": meta.get("longName") or code,
        "nation": "US",
        "price": round(price * float(fx_meta["regularMarketPrice"]), 2),
        "change": round((price / ordered[-2] - 1) * 100, 2) if len(ordered) > 1 else 0,
        "time": datetime.fromtimestamp(meta["regularMarketTime"], KST).strftime("%Y-%m-%d %H:%M"),
        "days": days,
    }


Found = tuple[str | None, list[dict[str, str]]]


def update(known: dict[str, Found]) -> None:
    """Fetch once for every person. `known` remembers name lookups between runs."""
    people: dict[Path, tuple[list[str], dict[str, str]]] = {}
    oldest = date.today()
    for folder in sorted(p for p in DATA.iterdir() if p.is_dir()):
        files = sorted(folder.glob("*.xlsx"), key=lambda p: p.stat().st_mtime)
        files = [p for p in files if not p.name.startswith("~$")]
        if not files:
            continue
        try:
            names = product_names(files[-1])
        except (OSError, zipfile.BadZipFile, KeyError, ET.ParseError):
            print(f"{folder.name}: 엑셀을 읽지 못해 건너뜁니다 ({files[-1].name}).")
            continue
        oldest = min(oldest, date.fromtimestamp(files[-1].stat().st_mtime))
        people[folder] = (names, user_codes(folder))
    if not people:
        raise SystemExit("banksalad 폴더에서 사람별 뱅크샐러드 엑셀을 찾지 못했습니다.")

    def look_up(name: str) -> tuple[str, Found | None]:
        try:
            return name, find_code(name)
        except (OSError, ValueError, KeyError):
            return name, None

    def fetch(code: str) -> tuple[str, dict[str, Any] | None]:
        try:
            start = oldest - timedelta(days=30)
            if FUND_CODE.fullmatch(code):
                return code, fund_quote(code)
            return code, korean_quote(code, start) if KR_CODE.fullmatch(code) else us_quote(code)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            print(f"{code}: 시세를 가져오지 못했습니다 ({error}).")
            return code, None

    with ThreadPoolExecutor(4) as pool:
        new = {n for names, _ in people.values() for n in names if plain(n) not in known}
        for name, answer in pool.map(look_up, sorted(new)):
            if answer:
                known[plain(name)] = answer
        codes = {c for _, own in people.values() for c in own.values() if c != "-"}
        codes |= {c for names, _ in people.values() for n in names if (c := known.get(plain(n), (None, []))[0])}
        quotes = {code: quote for code, quote in pool.map(fetch, sorted(codes)) if quote}

    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    for folder, (names, own) in people.items():
        target = folder / OUTPUT
        try:
            before = json.loads(target.read_text(encoding="utf-8")).get("quotes", {})
        except (OSError, ValueError, AttributeError):
            before = {}
        answers = {plain(n): known.get(plain(n), (None, [])) for n in names}
        found = {n: code for n, (code, _) in answers.items() if code}
        near = {n: similar for n, (_, similar) in answers.items() if similar}
        wanted = set(found.values()) | {c for c in own.values() if c != "-"}
        # Keep the last price when one product fails.
        mine = {c: dict(quotes.get(c) or before[c]) for c in sorted(wanted) if c in quotes or c in before}
        # Fund prices go back one month only, so keep the older days already saved.
        for code in mine:
            if FUND_CODE.fullmatch(code):
                mine[code]["days"] = {**before.get(code, {}).get("days", {}), **mine[code]["days"]}
        temp = target.with_suffix(".tmp")
        data = {"at": now, "names": found, "near": near, "quotes": mine}
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        temp.replace(target)
        missing = sorted({n for n in names if plain(n) not in found and plain(n) not in own})
        print(f"{now[:16]} {folder.name}: 시세 {len([c for c in wanted if c in quotes])}개를 가져왔습니다.")
        if missing:
            print("  이름이 정확히 같은 종목이 없는 상품: " + ", ".join(missing))


def main() -> None:
    parser = argparse.ArgumentParser(description="보유 종목의 시세를 가져옵니다.")
    parser.add_argument("--watch", nargs="?", type=int, const=60, metavar="초", help="계속 가져옵니다 (기본 60초마다)")
    args = parser.parse_args()
    if not DATA.is_dir():
        raise SystemExit("banksalad 폴더가 없습니다. banksalad/<이름>/ 폴더를 만들고 뱅크샐러드 엑셀을 넣어 주세요.")
    known: dict[str, Found] = {}
    update(known)
    if args.watch is None:
        return
    print("계속 가져오는 중입니다. 멈추려면 Ctrl+C를 누르세요.")
    try:
        while True:
            time.sleep(max(30, args.watch))
            update(known)
    except KeyboardInterrupt:
        print("멈췄습니다.")


if __name__ == "__main__":
    main()
