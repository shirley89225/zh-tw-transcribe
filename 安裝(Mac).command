#!/bin/bash
cd "$(dirname "$0")"
echo "============================================"
echo "  正在安裝逐字稿轉譯工具所需的套件..."
echo "  第一次執行需要幾分鐘，請耐心等候"
echo "============================================"

if ! command -v python3 &> /dev/null; then
    echo "找不到 python3，請先到 https://www.python.org/downloads/ 安裝 Python"
    read -p "按 Enter 鍵結束..."
    exit 1
fi

python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt

echo ""
echo "安裝完成！之後只要雙擊「啟動(Mac).command」就可以使用。"
read -p "按 Enter 鍵結束..."
