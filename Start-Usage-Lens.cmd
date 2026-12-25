@echo off
setlocal
cd /d "%~dp0"
set "PYEXE="
where py.exe >nul 2>&1
if not errorlevel 1 for /f "delims=" %%P in ('py.exe -3 -B -c "import sys,tkinter; assert sys.version_info[:2] >= (3,11); print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
if not defined PYEXE where python.exe >nul 2>&1
if not defined PYEXE if not errorlevel 1 for /f "delims=" %%P in ('python.exe -B -c "import sys,tkinter; assert sys.version_info[:2] >= (3,11); print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
if not defined PYEXE goto Missing
for %%P in ("%PYEXE%") do set "PYW=%%~dpPpythonw.exe"
if /I "%~1"=="--verify" goto Verify
set "MODE="
if /I "%~1"=="--demo" set "MODE=--demo"
if exist "%PYW%" (
  start "" "%PYW%" -B -m codearts_usage %MODE%
  exit /b
 )
start "" "%PYEXE%" -B -m codearts_usage %MODE%
exit /b
:Verify
"%PYEXE%" -B -m codearts_usage --demo --smoke-ui
exit /b %ERRORLEVEL%
:Missing
echo Python 3.11 or later with Tkinter could not be found.
pause
exit /b 1
