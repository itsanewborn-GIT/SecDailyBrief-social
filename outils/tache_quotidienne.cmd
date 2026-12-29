@echo off
setlocal
rem Tache planifiee : rapport du jour -> page GitHub Pages -> posts (si secrets presents).
set "RACINE=D:\Security Code GitHub\SecDailyBrief-social"
set "PYTHONPATH=%RACINE%\src"
if exist "D:\Security Code GitHub\SecDailyBrief-social-secrets\env.cmd" call "D:\Security Code GitHub\SecDailyBrief-social-secrets\env.cmd"
if not exist "%RACINE%\state" mkdir "%RACINE%\state"
cd /d "%RACINE%"
echo [%DATE% %TIME%] quotidien >> "%RACINE%\state\tache-quotidienne.log"
"D:\Security Code GitHub\SecDailyBrief\.venv\Scripts\python.exe" -m secdailybrief_social quotidien >> "%RACINE%\state\tache-quotidienne.log" 2>&1
set "CODE=%ERRORLEVEL%"
echo [%DATE% %TIME%] fin quotidien code=%CODE% >> "%RACINE%\state\tache-quotidienne.log"
exit /b %CODE%
