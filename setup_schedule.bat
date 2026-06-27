@echo off
REM ============================================================
REM  Registers the NSE Market Monitor as a Windows scheduled task.
REM  Schedule: every 60 min, Mon-Fri, from 09:15 until 15:30 (IST).
REM  Runs under the current user (no admin needed).
REM ============================================================

schtasks /create ^
 /tn "NSE Market Monitor" ^
 /tr "\"C:\MyDrive\DhanYoutube\run_nse_monitor.bat\"" ^
 /sc WEEKLY ^
 /d MON,TUE,WED,THU,FRI ^
 /st 09:15 ^
 /ri 60 ^
 /et 15:30 ^
 /f

echo.
echo ============================================================
echo Exit code: %errorlevel%   (0 = success)
echo ============================================================
pause
