@echo off
rem Fix phone access: add firewall rule for port 8301 and show phone URL
rem Requires admin: this script self-elevates via PowerShell

net session >nul 2>nul
if %errorlevel%==0 goto dofix

echo Requesting administrator permission (UAC prompt will appear)...
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b

:dofix
echo [1/3] Adding Windows Firewall inbound rule for TCP 8301...
netsh advfirewall firewall show rule name="AutoInsight AI 8301" >nul 2>nul
if %errorlevel%==0 (
    echo Rule already exists.
) else (
    netsh advfirewall firewall add rule name="AutoInsight AI 8301" dir=in action=allow protocol=TCP localport=8301
)

echo.
echo [2/3] Detecting Wi-Fi IP address...
powershell -NoProfile -Command "$ip=(Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias 'Wi-Fi' -ErrorAction SilentlyContinue).IPAddress; if(-not $ip){ $ip=(Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254*' -and $_.InterfaceAlias -notlike '*vEthernet*'} | Select-Object -First 1).IPAddress }; Write-Host ''; Write-Host ('  Phone URL:  http://' + $ip + ':8301') -ForegroundColor Green; Write-Host ''"

echo [3/3] Checking backend on 8301...
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri http://127.0.0.1:8301/api/health -TimeoutSec 3 -UseBasicParsing | Out-Null; Write-Host '  Backend is RUNNING.' -ForegroundColor Green } catch { Write-Host '  Backend NOT running. Start it first with 电脑端体验AutoInsight.bat' -ForegroundColor Yellow }"

echo.
echo IMPORTANT: your current Wi-Fi is a PUBLIC hotel network (IHG ONE REWARDS).
echo Most hotel Wi-Fi enables "client isolation": phones CANNOT reach your PC
echo even with the firewall open. If the phone still cannot connect:
echo   Option A: enable phone hotspot, connect PC to the hotspot, re-run this
echo             script to get the new IP, then open that IP:8301 on the phone.
echo   Option B: use a home/office router Wi-Fi without client isolation.
echo.
pause