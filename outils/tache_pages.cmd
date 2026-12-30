@echo off
setlocal
rem Tache planifiee : page HTML du jour et index, sans aucun post ni secret social.
set "RACINE=D:\Security Code GitHub\SecDailyBrief-social"
set "PYTHONPATH=%RACINE%\src"
if not exist "%RACINE%\state" mkdir "%RACINE%\state"
cd /d "%RACINE%"
echo [%DATE% %TIME%] pages >> "%RACINE%\state\tache-pages.log"
"D:\Security Code GitHub\SecDailyBrief\.venv\Scripts\python.exe" -m secdailybrief_social pages >> "%RACINE%\state\tache-pages.log" 2>&1
set "CODE=%ERRORLEVEL%"
echo [%DATE% %TIME%] fin pages code=%CODE% >> "%RACINE%\state\tache-pages.log"
exit /b %CODE%
