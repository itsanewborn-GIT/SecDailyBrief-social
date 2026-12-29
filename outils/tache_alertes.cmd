@echo off
setlocal
rem Tache horaire : poste les alertes nouvelles (alertes_envoyees.json) si un reseau est configure.
set "RACINE=D:\Security Code GitHub\SecDailyBrief-social"
set "PYTHONPATH=%RACINE%\src"
if exist "D:\Security Code GitHub\SecDailyBrief-social-secrets\env.cmd" call "D:\Security Code GitHub\SecDailyBrief-social-secrets\env.cmd"
if not exist "%RACINE%\state" mkdir "%RACINE%\state"
cd /d "%RACINE%"
echo [%DATE% %TIME%] alertes >> "%RACINE%\state\tache-alertes.log"
"D:\Security Code GitHub\SecDailyBrief\.venv\Scripts\python.exe" -m secdailybrief_social alertes >> "%RACINE%\state\tache-alertes.log" 2>&1
set "CODE=%ERRORLEVEL%"
echo [%DATE% %TIME%] fin alertes code=%CODE% >> "%RACINE%\state\tache-alertes.log"
exit /b %CODE%
