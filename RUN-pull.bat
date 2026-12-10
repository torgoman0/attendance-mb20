@echo off
chcp 65001 >nul
cd /d "%~dp0"
title ZKTeco MB20 - pull punches
echo.
where py >nul 2>nul
if %errorlevel%==0 (
  py zk-pull.py %*
) else (
  python zk-pull.py %*
)
echo.
echo ------------------------------------------------
echo Finished. Press any key to close this window.
pause >nul
