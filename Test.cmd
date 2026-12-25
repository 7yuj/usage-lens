@echo off
setlocal
cd /d "%~dp0"
set "PYEXE="
where py.exe >nul 2>&1
if not errorlevel 1 for /f "delims=" %%P in ('py.exe -3 -B -c "import sys,tkinter; assert sys.version_info[:2] >= (3,11); print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
if not defined PYEXE where python.exe >nul 2>&1
if not defined PYEXE if not errorlevel 1 for /f "delims=" %%P in ('python.exe -B -c "import sys,tkinter; assert sys.version_info[:2] >= (3,11); print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
if not defined PYEXE goto Missing
"%PYEXE%" -B -m unittest discover -s tests -v
if errorlevel 1 exit /b 1
"%PYEXE%" -B -m codearts_usage --demo --snapshot
if errorlevel 1 exit /b 1
"%PYEXE%" -B -m codearts_usage --demo --benchmark
if errorlevel 1 exit /b 1
call "%~dp0Start-Usage-Lens.cmd" --verify
exit /b %ERRORLEVEL%
:Missing
echo Python 3.11 or later with Tkinter could not be found.
exit /b 1
