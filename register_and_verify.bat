@echo off
if not exist "C:\MyDrive\DhanYoutube\logs" mkdir "C:\MyDrive\DhanYoutube\logs"
set "OUT=C:\MyDrive\DhanYoutube\logs\task_verify.txt"

schtasks /create ^
 /tn "NSE Market Monitor" ^
 /tr "\"C:\MyDrive\DhanYoutube\run_nse_monitor.bat\"" ^
 /sc WEEKLY ^
 /d MON,TUE,WED,THU,FRI ^
 /st 09:15 ^
 /ri 60 ^
 /du 0006:15 ^
 /k ^
 /f > "%OUT%" 2>&1

echo. >> "%OUT%"
echo ========== QUERY ========== >> "%OUT%"
schtasks /query /tn "NSE Market Monitor" /v /fo LIST >> "%OUT%" 2>&1
