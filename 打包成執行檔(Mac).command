#!/bin/bash
cd "$(dirname "$0")"

echo "============================================"
echo "  準備打包成獨立執行檔（.app）"
echo "  這個步驟只需要做一次，之後產生的 .app"
echo "  可以複製到任何 Mac 上直接雙擊使用"
echo "  （不需要再安裝 Python）"
echo "============================================"

if ! command -v python3 &> /dev/null; then
    echo "找不到 python3，請先安裝 Python 才能執行「打包」這個步驟。"
    echo "打包完成之後產生的 .app，未來使用就完全不需要 Python 了。"
    read -p "按 Enter 鍵結束..."
    exit 1
fi

echo ""
echo "安裝所需套件..."
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
python3 -m pip install pyinstaller

echo ""
echo "開始打包，可能需要 10~20 分鐘，請耐心等候，不要關閉視窗..."
python3 -m PyInstaller --noconfirm --windowed --name "逐字稿轉譯工具" \
    --icon "icon.icns" \
    --collect-all faster_whisper \
    --collect-all ctranslate2 \
    --collect-all opencc \
    --collect-all docx \
    --collect-all reportlab \
    --collect-all customtkinter \
    transcribe_app.py

echo ""
if [ -d "dist/逐字稿轉譯工具.app" ]; then
    echo "============================================"
    echo "  打包完成！"
    echo "  執行檔位置：dist/逐字稿轉譯工具.app"
    echo "  之後可以把這個 .app 複製到任何地方使用。"
    echo ""
    echo "  提醒：第一次雙擊開啟時，Mac 可能會顯示"
    echo "  「無法確認開發者」的警告，這是正常的，"
    echo "  請在該 App 上按右鍵 -> 打開，再確認一次即可。"
    echo "============================================"
else
    echo "打包似乎沒有成功，請往上捲動查看錯誤訊息。"
fi
read -p "按 Enter 鍵結束..."
