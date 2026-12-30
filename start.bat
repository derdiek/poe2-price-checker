@echo off
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw main.pyw & exit /b)
where pythonw >nul 2>nul && (start "" pythonw main.pyw & exit /b)
echo Python fehlt. Bitte von https://www.python.org installieren (Version 3.11 oder neuer).
pause
