# 내역 받기: 사이트를 차례로 열고, 직접 내려받은 파일을 '받은파일' 폴더로 복사합니다.
# 아이디·비밀번호·인증서는 다루지 않으며, 인터넷으로 아무것도 보내지 않습니다.
param([string[]]$Watch, [switch]$NoOpen)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dest = Join-Path $root '받은파일'
if (-not (Test-Path -LiteralPath $dest)) { New-Item -ItemType Directory -Path $dest | Out-Null }
if (-not $Watch) {
  $down = $null
  try { $down = (Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders').'{374DE290-123F-4565-9164-39C4925E467B}' } catch {}
  if (-not $down) { $down = Join-Path $env:USERPROFILE 'Downloads' }
  $Watch = @([Environment]::ExpandEnvironmentVariables($down), [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('MyDocuments'))
}
$Watch = @($Watch | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique)

function Get-Files {
  foreach ($w in $Watch) {
    Get-ChildItem -LiteralPath $w -File -ErrorAction SilentlyContinue |
      Where-Object { $_.Extension -match '^\.(xls|xlsx|csv)$' -and $_.Name -notlike '~$*' }
  }
}
function Get-Key($f) { '{0}|{1}|{2}' -f $f.FullName, $f.Length, $f.LastWriteTimeUtc.Ticks }
function Test-Ready($f) {
  try { $s = [IO.File]::Open($f.FullName, 'Open', 'Read', 'Read'); $n = $s.Length; $s.Close(); return $n -gt 0 } catch { return $false }
}

$sites = @(
  @{ Name = '우리은행';   Url = 'https://www.wooribank.com';   Help = '개인뱅킹 로그인 > 조회 > 거래내역조회 > 기간 선택 > 엑셀 저장' },
  @{ Name = '카카오뱅크'; Url = 'https://www.kakaobank.com';   Help = '휴대폰 앱: 계좌 > 거래내역 > 엑셀 파일을 이메일로 보내기. 그 다음 PC 메일에서 첨부파일을 저장하세요.' },
  @{ Name = '삼성증권';   Url = 'https://www.samsungpop.com';  Help = '홈페이지 또는 POP HTS [4205] 종합잔고 > 종목별 잔고를 엑셀로 저장' }
)

$total = 0
foreach ($s in $sites) {
  Write-Host ''
  Write-Host ("==== {0} ====" -f $s.Name) -ForegroundColor Yellow
  Write-Host $s.Help
  $a = Read-Host '시작하려면 Enter, 건너뛰려면 N'
  if ($a -match '^[nNㅜ]') { continue }
  $seen = @{}; Get-Files | ForEach-Object { $seen[(Get-Key $_)] = 1 }
  if (-not $NoOpen) { Start-Process $s.Url }
  Write-Host '직접 로그인해서 파일을 저장하세요. 저장되면 자동으로 알아챕니다.'
  Write-Host '계좌가 여러 개면 이어서 받으면 됩니다. 이 은행이 끝나면 이 창에서 Enter를 누르세요.'
  $sizes = @{}
  while ($true) {
    foreach ($f in @(Get-Files)) {
      $k = Get-Key $f
      if ($seen[$k]) { continue }
      if ($sizes[$f.FullName] -ne $f.Length) { $sizes[$f.FullName] = $f.Length; continue }
      if (-not (Test-Ready $f)) { continue }
      $seen[$k] = 1
      $y = Read-Host ("  찾음: {0}  - {1} 파일이 맞으면 Enter, 아니면 N" -f $f.Name, $s.Name)
      if ($y -match '^[nNㅜ]') { continue }
      $n = 1
      do { $to = Join-Path $dest ('{0}_{1}_{2}{3}' -f $s.Name, (Get-Date -Format 'yyyyMMdd_HHmmss'), $n, $f.Extension.ToLower()); $n++ } while (Test-Path -LiteralPath $to)
      try { Copy-Item -LiteralPath $f.FullName -Destination $to; $total++; Write-Host '  받은파일 폴더에 넣었습니다.' -ForegroundColor Green }
      catch { Write-Host ('  복사하지 못했습니다: ' + $_.Exception.Message) -ForegroundColor Red }
    }
    $done = $false
    if ([Console]::IsInputRedirected) { if ($env:COLLECT_TEST_DONE -and (Test-Path $env:COLLECT_TEST_DONE)) { Remove-Item $env:COLLECT_TEST_DONE; $done = $true } }
    else { while ([Console]::KeyAvailable) { if ([Console]::ReadKey($true).Key -eq 'Enter') { $done = $true } } }
    if ($done) { break }
    Start-Sleep -Milliseconds 700
  }
}
Write-Host ''
Write-Host ("파일 {0}개를 모았습니다. 대시보드에서 '받은 파일 반영하기'를 누르세요." -f $total) -ForegroundColor Yellow
$dash = Join-Path $root '내 자산 대시보드.html'
if (-not $NoOpen -and (Test-Path -LiteralPath $dash)) { Start-Process -FilePath $dash }
Read-Host '창을 닫으려면 Enter' | Out-Null
