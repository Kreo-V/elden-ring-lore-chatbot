@echo off
setlocal
pushd "%~dp0"
if errorlevel 1 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "voice\setup.ps1"
if errorlevel 1 (
    echo Voice setup failed. Review the message above.
    pause
    popd
    exit /b 1
)
pause
popd
exit /b 0
