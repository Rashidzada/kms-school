@echo off
title Kohisar Model School ^& College (KMS) - Server Runner
color 1F

:: Determine Project Directory (Portable detection)
set "PROJECT_DIR="
if exist "%~dp0manage.py" set "PROJECT_DIR=%~dp0"
if not defined PROJECT_DIR if exist "%cd%\manage.py" set "PROJECT_DIR=%cd%"
if not defined PROJECT_DIR if exist "C:\Users\RashidZada\Desktop\Django-School-Management-System\manage.py" set "PROJECT_DIR=C:\Users\RashidZada\Desktop\Django-School-Management-System"
if not defined PROJECT_DIR if exist "C:\kms-school\manage.py" set "PROJECT_DIR=C:\kms-school"
if not defined PROJECT_DIR if exist "C:\KMS_Software\manage.py" set "PROJECT_DIR=C:\KMS_Software"
if not defined PROJECT_DIR set "PROJECT_DIR=%~dp0"

:: Remove trailing slash if present
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"

cd /d "%PROJECT_DIR%"

cls
echo ==============================================================================
echo           KOHISAR MODEL SCHOOL ^& COLLEGE - QALAGAY SWAT
echo      Student Information, Fee ^& Payroll Management System (KMS)
echo ==============================================================================
echo.
echo [*] Location: %PROJECT_DIR%
echo.

:: 1. Check PostgreSQL Service (supports v18, v17, v16, v15, v14, or generic postgresql)
echo [*] Checking PostgreSQL Database Service...
for %%S in (postgresql-x64-18 postgresql-x64-17 postgresql-x64-16 postgresql-x64-15 postgresql-x64-14 postgresql) do (
    sc query %%S 2>nul | find "RUNNING" >nul 2>&1
    if not errorlevel 1 (
        echo     [OK] PostgreSQL Service [%%S] is running.
        goto :PG_DONE
    )
)

echo     [!] Starting PostgreSQL Service...
for %%S in (postgresql-x64-18 postgresql-x64-17 postgresql-x64-16 postgresql-x64-15 postgresql-x64-14 postgresql) do (
    net start %%S >nul 2>&1
    if not errorlevel 1 (
        echo     [OK] PostgreSQL Service [%%S] started successfully.
        goto :PG_DONE
    )
)
echo     [NOTE] Could not start PostgreSQL directly. If it is already running on a
echo            custom service name or port, startup will continue normally.

:PG_DONE
echo.

:: 2. Check Virtual Environment
echo [*] Checking Python Virtual Environment...
if not exist "%PROJECT_DIR%\venv\Scripts\python.exe" (
    color 4F
    echo     [ERROR] Virtual environment python.exe not found in:
    echo             %PROJECT_DIR%\venv\Scripts\python.exe
    echo.
    echo     Please run 'kms_setup.bat' first to initialize the environment.
    echo.
    pause
    exit /b 1
)
echo     [OK] Virtual Environment ready.
echo.

:: 3. Check Port 8000 & Free if Stale Process Exists
echo [*] Preparing Port 8000 for KMS Web Portal [PC + Mobile Wi-Fi LAN]...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000" ^| findstr "LISTENING"') do (
    echo     [!] Freeing existing process on port 8000 [PID: %%a]...
    taskkill /F /PID %%a >nul 2>&1
)
echo     [OK] Port 8000 is ready.
echo.

:: 3b. Ensure Windows Firewall allows Wi-Fi LAN Mobile Access on TCP Port 8000
netsh advfirewall firewall show rule name="KMS School LAN Port 8000" >nul 2>&1
if not errorlevel 1 goto :FW_DONE

netsh advfirewall firewall add rule name="KMS School LAN Port 8000" dir=in action=allow protocol=TCP localport=8000 profile=any >nul 2>&1
if not errorlevel 1 (
    echo     [OK] Windows Firewall rule created for Mobile Wi-Fi LAN access on Port 8000.
    echo.
    goto :FW_DONE
)
echo     [NOTE] If your mobile phone cannot connect over Wi-Fi, run
echo            'kms_allow_mobile_firewall.bat' ONCE as Administrator.
echo.

:FW_DONE

:: 3c. Detect Local Wi-Fi / LAN IPv4 Address (using Python — zero CMD parsing issues)
set "LAN_IP=127.0.0.1"
for /f "delims=" %%i in ('venv\Scripts\python.exe init_db.py --lan-ip 2^>nul') do set "LAN_IP=%%i"

:: 4. Launch Browser Automatically (Delayed by 2 seconds)
start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8000/"

:: 5. Display Portal Details
echo ==============================================================================
echo    APPLICATION LAUNCHED SUCCESSFULLY [PC + MOBILE WI-FI LAN ENABLED]
echo ==============================================================================
echo.
echo    PC URL:           http://127.0.0.1:8000/
echo    Mobile Wi-Fi URL: http://%LAN_IP%:8000/
echo    Mobile QR Hub:    http://%LAN_IP%:8000/mobile-connect/
echo    Admin Username:   admin
echo    Admin Password:   admin123
echo    Database Engine:  PostgreSQL [kms_db]
echo.
echo    [MOBILE] Connect your phone to the SAME Wi-Fi and scan the QR code on
echo             http://127.0.0.1:8000/mobile-connect/ (works with BOTH phone
echo             camera browser and the School Management SMS Android App!)
echo    [NOTE]   Keep this terminal window open while using the software.
echo             To stop the server, press CTRL+C or close this window.
echo ==============================================================================
echo.

:: 6. Run Django Development Server on all LAN interfaces (0.0.0.0:8000)
"%PROJECT_DIR%\venv\Scripts\python.exe" manage.py runserver 0.0.0.0:8000

if errorlevel 1 (
    color 4F
    echo.
    echo [ERROR] The server stopped unexpectedly.
    pause
)
