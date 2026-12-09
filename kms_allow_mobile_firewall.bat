@echo off
title KMS Mobile Wi-Fi LAN Firewall Setup
color 1F

:: Auto-elevate to Administrator if needed
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo Requesting Administrator permission to allow Mobile Wi-Fi access on Port 8000...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

echo ==============================================================================
echo    KMS SCHOOL PORTAL - WINDOWS FIREWALL SETUP FOR MOBILE WI-FI LAN
echo ==============================================================================
echo.

netsh advfirewall firewall delete rule name="KMS School LAN Port 8000" >nul 2>&1
netsh advfirewall firewall add rule name="KMS School LAN Port 8000" dir=in action=allow protocol=TCP localport=8000 profile=any

if %errorLevel% equ 0 (
    echo [OK] Windows Firewall now allows Mobile devices on the same Wi-Fi LAN
    echo      to connect to KMS School Portal on Port 8000!
) else (
    echo [ERROR] Could not add firewall rule. Please check Windows Defender Firewall settings.
)

echo.
pause
