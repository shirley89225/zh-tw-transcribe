@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo   準備打包成獨立執行檔（.exe）
echo   這個步驟只需要做一次，之後把產生的「整個資料夾」
echo   複製到其他 Windows 電腦上，就能雙擊裡面的 .exe 使用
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
    --icon "icon.ico" ^
    --add-data "icon.ico;." ^
    --collect-all faster_whisper ^
    --collect-all ctranslate2 ^
    --collect-all opencc ^
    --collect-all docx ^
    --collect-all reportlab ^
    --collect-all customtkinter ^
    transcribe_app.py

echo.
if exist "dist\逐字稿轉譯工具\逐字稿轉譯工具.exe" (
    echo ============================================
    echo   打包完成！
    echo   執行檔位置：dist\逐字稿轉譯工具\逐字稿轉譯工具.exe
    echo.
    echo   要搬到別處或分享時，請把 dist 裡的
    echo   「逐字稿轉譯工具」整個資料夾一起搬，
    echo   不能只拿 .exe，少了旁邊的 _internal 會打不開。
    echo.
    echo   想放桌面：對 .exe 按右鍵，選「傳送到」，
    echo   再選「桌面（建立捷徑）」。
    echo ============================================
) else (
    echo 打包似乎沒有成功，請往上捲動查看錯誤訊息。
)
pause
