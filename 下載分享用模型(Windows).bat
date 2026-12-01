@echo off
chcp 65001 >nul
cd /d "%~dp0"
python "準備分享用模型.py"
echo.
pause
