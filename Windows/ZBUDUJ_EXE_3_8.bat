@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Brak Python Launcher. Zainstaluj Python 3.10 lub 3.11 x64.
  pause
  exit /b 1
)
py -3.10 -m pip --version >nul 2>nul
if not errorlevel 1 (
  set "PY=3.10"
) else (
  py -3.11 -m pip --version >nul 2>nul
  if errorlevel 1 (
    echo Zainstaluj Python 3.10 lub 3.11 x64.
    pause
    exit /b 1
  )
  set "PY=3.11"
)
py -%PY% -m pip install --upgrade pyinstaller tzdata
if errorlevel 1 goto error
py -%PY% -m PyInstaller --noconfirm --onefile --windowed --clean --name Multi_Multi_Analyzer_3_8 --collect-all tzdata Multi_Multi_Analyzer_3_8.py
if errorlevel 1 goto error
echo.
echo GOTOWE: dist\Multi_Multi_Analyzer_3_8.exe
pause
exit /b 0
:error
echo Budowanie nie powiodlo sie.
pause
exit /b 1
