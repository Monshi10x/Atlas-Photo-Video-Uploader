@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
py -3 --version >nul 2>&1
if errorlevel 1 (
 echo Please install Python 3.11 or newer from https://www.python.org/downloads/windows/
 echo Include the Python launcher during installation, then run START.bat again.
 pause
 exit /b 1
)
py -3 -m venv .venv
if errorlevel 1 goto fail
:deps
.venv\Scripts\python.exe -m pip install -r src\requirements.txt
if errorlevel 1 goto fail
rem Older installs have the plain CPU "onnxruntime" package, which shares its files with
rem onnxruntime-directml (GPU): remove it, then reinstall DirectML so its files are complete.
.venv\Scripts\python.exe -m pip show onnxruntime >nul 2>&1
if errorlevel 1 goto run
.venv\Scripts\python.exe -m pip uninstall -y onnxruntime
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install --force-reinstall --no-deps onnxruntime-directml==1.22.0
if errorlevel 1 goto fail
:run
.venv\Scripts\python.exe src\app.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup or launch failed. See the error above. Check your internet connection.
pause
exit /b 1
