@echo off
rem Builds "FREE TRIAL LINKS.exe": the React page first, then one exe with it inside.
cd /d "%~dp0ui" || exit /b 1
call npm install || exit /b 1
call npm run build || exit /b 1
cd /d "%~dp0"
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --onefile --windowed --name "FREE TRIAL LINKS" --add-data "ui\dist;ui\dist" --hidden-import clr app.py || exit /b 1
copy /y "dist\FREE TRIAL LINKS.exe" . >nul
echo Built "FREE TRIAL LINKS.exe"
