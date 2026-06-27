@echo off
REM ============================================================
REM  NSE Market Monitor - runner
REM  Runs the python snapshot and writes a timestamped log file.
REM ============================================================
cd /d "C:\MyDrive\DhanYoutube"
if not exist "logs" mkdir "logs"

REM locale-proof timestamp via PowerShell -> yyyyMMdd_HHmm
for /f "delims=" %%t in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmm"') do set "TS=%%t"

python "C:\MyDrive\DhanYoutube\nse_market_monitor.py" > "logs\nse_%TS%.log" 2>&1
