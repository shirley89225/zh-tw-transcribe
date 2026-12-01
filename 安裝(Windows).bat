@echo off
chcp 65001 >nul
echo ============================================
echo   正在安裝逐字稿轉譯工具所需的套件...
echo   第一次執行需要幾分鐘，請耐心等候
echo ============================================
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo 找不到 Python，請先到 https://www.python.org/downloads/ 安裝 Python
    echo 安裝時請務必勾選「Add Python to PATH」
    pause
    exit /b 1
)

python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo.
echo 安裝完成！之後只要雙擊「啟動(Windows).bat」就可以使用。
pause
