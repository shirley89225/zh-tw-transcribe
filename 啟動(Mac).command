#!/bin/bash
cd "$(dirname "$0")"
python3 transcribe_app.py
if [ $? -ne 0 ]; then
    echo ""
    echo "程式發生錯誤，若尚未安裝套件，請先執行「安裝(Mac).command」"
    read -p "按 Enter 鍵結束..."
fi
