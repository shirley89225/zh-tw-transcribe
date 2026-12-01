@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo   準備打包成獨立執行檔（.exe）
echo   這個步驟只需要做一次，之後產生的 .exe
echo   可以複製到任何 Windows 電腦上直接雙擊使用
echo   （不需要再安裝 Python）
echo ============================================

where python >nul 2>nul
if errorlevel 1 (
    echo 找不到 Python，請先安裝 Python 才能執行「打包」這個步驟。
    echo 打包完成之後產生的 .exe，未來使用就完全不需要 Python 了。
    pause
    exit /b 1
)

echo.
echo 安裝所需套件...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller

echo.
echo 開始打包，可能需要 10~20 分鐘，請耐心等候，不要關閉視窗...
python -m PyInstaller --noconfirm --windowed --name "逐字稿轉譯工具" ^
    --collect-all faster_whisper ^
    --collect-all ctranslate2 ^
    --collect-all opencc ^
    --collect-all docx ^
    --collect-all reportlab ^
    --collect-all customtkinter ^
    transcribe_app.py

echo.
if exist "dist\逐字稿轉譯工具.exe" (
    echo ============================================
    echo   打包完成！
    echo   執行檔位置：dist\逐字稿轉譯工具.exe
    echo   之後可以把這個 .exe 複製到任何地方
    echo   （USB、其他電腦皆可），雙擊即可使用。
    echo ============================================
) else (
    echo 打包似乎沒有成功，請往上捲動查看錯誤訊息。
)
pause
