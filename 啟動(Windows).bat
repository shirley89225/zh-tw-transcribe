@echo off
chcp 65001 >nul
cd /d "%~dp0"
python transcribe_app.py
if errorlevel 1 (
    echo.
    echo 程式發生錯誤，若尚未安裝套件，請先執行「安裝(Windows).bat」
    pause
)
