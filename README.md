# Household Asset Dashboard

A private, offline dashboard that reads BankSalad Excel exports and shows net
worth, monthly income and spending, savings goals and investments for one or
more people. Python builds it into a single HTML file. All data stays on your computer.

## Setup

Requires Windows, Chrome or Edge, and Python 3.11 or newer. Conda is not required.

1. Install Python from [python.org](https://www.python.org/downloads/windows/).
   If the installer offers **Add python.exe to PATH**, check it.
2. Open a new PowerShell window and check the version:

   ```powershell
   python --version
   ```

   If the Microsoft Store opens or the command is not found, install Python
   again with the PATH option checked.
3. Get this project: click **Code ▸ Download ZIP** on GitHub and extract it, or
   use `git clone`. Open PowerShell in the project folder, the one that contains
   `README.md`.
4. Install the packages. The project only uses Python's standard library, so
   `requirements.txt` is empty for now and this step installs nothing:

   ```powershell
   python -m pip install -r requirements.txt
   ```

5. Build the dashboard and open it:

   ```powershell
   python tools/build.py --open
   ```

If you prefer conda, create an environment once, then do steps 3 to 5 in it:

```powershell
conda create -n py311 python=3.11
conda activate py311
```

Then create a folder `banksalad/<person>/` in the project folder and put the
BankSalad Excel file there. See [Monthly use](#monthly-use).

Open the generated HTML in Chrome or Edge. Preview panes inside other apps, such
as the Claude desktop app, cannot open folders or load saved data.

### Without Python

Someone who only uses the dashboard does not need Python. Give them the finished
`내 자산 대시보드.html`, which is not in this repository, and have them open it in Chrome
or Edge. Importing Excel files, saving changes and all charts work the same.

Python is only needed to rebuild the HTML after changing `src/` and to fetch
market prices. Without prices, investments show the values from the Excel file.

## Where your changes are saved

Everything you change in the dashboard is written to
`banksalad/<person>/dashboard-data.json` a moment later: exclusions, card bills,
account types, loans, homes, categories, deleted or added transactions and
assets, budgets, goals and net worth history. These files are never committed.

- The file always goes in that person's own folder, whether you open
  `banksalad` or the person's folder directly.
- Open the same folder on another computer, click **받은 파일 반영하기**, and the
  changes come back. Changes made in two places are merged item by item.
- Shared settings (overall budget, target mix, shared goals, categories) are
  kept in every open person's file.
- The browser asks once for permission to edit the folder. Without it, changes
  stay in the browser and **폴더에 기록하기** appears.
- Deleted transactions stay deleted when a later Excel file contains them. Use
  **삭제한 거래 보기** to restore one.

Older record files directly under `banksalad/` are moved automatically.

## Accounts and assets

Each section lists the largest amounts first. Investment products are grouped by
person and financial company; click a group to see its products. The BankSalad file
does not say which account holds a product, so several accounts at one company
appear as one group.

## Default exclusions

The first time a person's file is loaded, the dashboard asks which assets and
loans to count in net worth. Unchecked items are remembered per person.

To change the choice later, click **기본 제외 항목** in the accounts section.


## Card bills

Card purchases and the monthly card bill would count the same money twice. The
dashboard finds bill payments in any account by name and asks once per card
company whether its purchases are in the file. If so, the bill is left out of
spending. Unanswered bills stay in spending and are marked for review.

To change the answers, click **카드대금 설정 바꾸기** in the monthly section.

## Savings and investment accounts

Monthly figures are split into income, spending, savings and investment. Click
**저축·투자 계좌 정하기** to mark each account as 일반 (everyday), 저축 (savings)
or 투자 (investment). The dashboard also asks when it finds a likely new one.

- Money moved into a savings or investment account is not spending, and money
  taken out is not income.
- Transfers are matched by person, amount and time, then by date (within one day).
- Accounts without transactions in the file, such as brokerages, are matched by
  the transfer name.

## Regular deposits missing from the file

Some deposits, such as an employer's pension contribution, never appear in the
BankSalad file. Click **정기 입금 목록·등록** to see
what is registered and to enter the amount, day and period. The
same amount is added to income and to investment or savings, so the money left
over does not change. Nothing is added once the real deposit shows up in the file.

## Market prices

BankSalad files only hold the value on the day of export. To use current prices:

```powershell
python tools/prices.py --watch
```

It looks up each investment, saves the prices in `banksalad/<person>/prices.json`
and repeats every 60 seconds until you press Ctrl+C. Leave out `--watch` to fetch
once. An open dashboard picks up new prices within about 30 seconds.

- Only product names and ticker codes are sent, to Naver Finance, Yahoo Finance
  and FunETF. These are unofficial sources: prices can be late or wrong, or stop working.
- Korean and US listings and Korean funds are supported. Products without an exact name match keep the
  value from the file. Click **종목 연결** in the investment section to pick a similar
  product, type a code, or keep the file's value.

## Net worth chart

The top chart shows net worth and each asset type. Every month is recorded once
the dashboard has data for it. Earlier months are estimates, drawn as dashed
lines: accounts are rolled back through their transactions, and investments
subtract later deposits without knowing past market prices.

## Home and mortgage

Click **부동산 등록** in the accounts section to enter a home price and link its
mortgage. One home per person; add others as ordinary assets.

- The home and its mortgage are always counted in net worth together or left out
  together. Net worth is shown both with and without the home, and the trend
  line leaves the home out.
- Payments for buying the home are left out of spending only if you pick them.
  They are still subtracted from the money left over.

## Loan repayment

Each loan in the accounts section has a **상환 거래 연결** button. Pick the
transactions that repay the loan; later ones with the same name are linked too.

- Each payment is split into interest and principal from the rate and the days
  between payments, and the principal is taken off the balance. A new Excel
  file resets the balance to the bank's figure.
- Add the repayment type (원리금균등, 원금균등, 체증식, 만기일시) and maturity
  month to see the expected balance in later years.
- The full payment stays in spending under **대출 상환**.

## Folder layout

```text
household-asset-dashboard/
├─ banksalad/<person>/   Excel files and dashboard-data.json, one folder per person (not committed)
├─ docs/                 Images used in the guide
├─ src/                  Dashboard source
├─ tools/                Python scripts: build the HTML, fetch prices
├─ requirements.txt      Python packages (none needed yet)
└─ 내 자산 대시보드.html   Generated dashboard (not committed)
```

Folder names under `banksalad/` are shown as people's names in the dashboard.
Use the real name printed on bank transfers, not a nickname: the dashboard compares
it with transfer names to find money sent to yourself or to each other. Do not
rename a folder once it is in use.

## How to export from BankSalad (뱅크샐러드에서 엑셀 받는 방법)

![뱅크샐러드 엑셀 받는 순서](docs/banksalad-export.png)

1. 뱅크샐러드 앱에서 **가계부**를 열고 위쪽 **톱니바퀴**를 누릅니다.
2. 설정 맨 아래의 **데이터 내보내기**를 누릅니다. **파일로 받기**가 나오면 이어서 누릅니다.
3. 기간(한 번에 최대 1년)과 받을 이메일을 넣습니다. 엑셀 비밀번호를 정하라고 나오면 기억해 두세요.
4. 메일로 온 엑셀을 PC의 `banksalad/<이름>/` 폴더에 저장합니다. 폴더 이름은 통장에 찍히는 실명으로 만드세요. 메일이 안 보이면 스팸함을 확인하세요.

기간 선택은 iOS 26.32.0, Android 26.34.0 이상에서 됩니다.
금액과 거래내역은 가린 화면입니다. 다음 입력 화면은 [공식 글](https://www.banksalad.com/articles/%EA%B0%80%EA%B3%84%EB%B6%80-%EC%97%91%EC%85%80-%EC%96%B4%ED%94%8C-%EC%B6%94%EC%B2%9C-%EC%96%91%EC%8B%9D)에서 볼 수 있습니다.
출처: [뱅크샐러드 고객센터](https://help.banksalad.com/207)

## Monthly use

1. Export the Excel file from the BankSalad app (see above).
2. Save it to `banksalad/<person>/`.
3. Open the dashboard and click **받은 파일 반영하기**. The first time, or after
   moving the folder, choose the `banksalad` folder with **폴더 다시 고르기**.
4. Click **백업 저장** to keep an extra backup.

By default every deposit counts as income and every withdrawal as spending,
except cancelled payments (the same card, name and amount charged and refunded
within 31 days), transfers between one person's own accounts, money moved to or from
savings and investments, and card bills that duplicate card purchases. Own
transfers are pairs of the same amount leaving one account and reaching another
within two minutes. When several person folders hold Excel files, transfers
between those people are left out of every view.
Turn on **이체로 기록된 돈을 모두 빼고 보기** to leave out every transfer,
including those to and from other people.

## Development

Edit `src/`, then run `python tools/build.py`. Do not edit the generated HTML.

## Third-party code

`src/vendor/xlsx.js` is [SheetJS](https://sheetjs.com), Apache License 2.0.
