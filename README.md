# Household Asset Dashboard

A private, offline dashboard that reads BankSalad Excel exports and shows net
worth, monthly income and spending, savings goals and investments for one or
more people. Python builds it into a single HTML file. All data stays in the browser.

## Setup

Requires Windows, Chrome or Edge, and a conda environment named `py311`.
No extra Python packages are needed.

```powershell
conda activate py311
copy config.example.json config.json   # then edit config.json
python tools/build.py --open
```

`config.json` holds personal settings and is never committed:

| Key | Meaning |
|---|---|
| `exclude_names` | Assets or loans left out of net worth by default if their name contains one of these |
| `exclude_mortgage_owners` | People whose mortgage is left out by default |

## Monthly use

1. Export the Excel file from the BankSalad app.
2. Save it to `뱅크샐러드/<person>/`.
3. Open the dashboard and click **받은 파일 반영하기**.

To gather files downloaded directly from banks, run `python tools/collect.py`.
You sign in yourself; the script only copies the downloaded files.

## Development

Edit `src/`, then run `python tools/build.py`. Do not edit the generated HTML.
Project rules are in [CLAUDE.md](CLAUDE.md).

## Third-party code

`src/vendor/xlsx.js` is [SheetJS](https://sheetjs.com), Apache License 2.0.
