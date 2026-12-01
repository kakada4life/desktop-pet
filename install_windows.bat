@echo off
title Desktop Pet installer
cd /d "%~dp0"
echo Installing Desktop Pet...
echo.

set PY=python
set PYW=pythonw
where py >nul 2>nul && set "PY=py" && set "PYW=pyw"
%PY% --version >nul 2>nul
if errorlevel 1 goto nopython

%PY% -m pip install --user --upgrade pycairo
if errorlevel 1 goto fail

%PY% desktop_pet.py --install
if errorlevel 1 goto fail

echo.
echo Done! Double-click "Desktop Pet" on your desktop (or find it in the Start menu).
start "" %PYW% "%~dp0desktop_pet.py"
pause
exit /b 0

:nopython
echo Python 3 is not installed.
echo Get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH"
echo during setup, then run this file again.
pause
exit /b 1

:fail
echo.
echo Something went wrong - see the messages above.
pause
exit /b 1
