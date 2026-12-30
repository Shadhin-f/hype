@echo off
rem Starts Hype. The first run sets up its packages in %USERPROFILE%\.fastpc
cd /d "%~dp0"
set "VENV=%USERPROFILE%\.fastpc\venv"
if not exist "%VENV%\Scripts\pythonw.exe" (
  echo Setting up Hype for the first time...
  python -m venv "%VENV%" || goto fail
  "%VENV%\Scripts\python.exe" -m pip install -q -r requirements.txt || goto fail
)
start "" "%VENV%\Scripts\pythonw.exe" -X utf8 -m pet.keeper
exit /b 0
:fail
echo Setup failed. The message above says why.
pause
exit /b 1
