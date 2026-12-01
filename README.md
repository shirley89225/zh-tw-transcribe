# 逐字稿 / SRT 轉譯工具（繁體中文・本機離線）

一個在**本機端**執行、**沒有時間長度限制**的語音轉文字工具。使用 [faster-whisper](https://github.com/SYSTRAN/faster-whisper)（OpenAI Whisper 的高效能版本）進行辨識，並自動將輸出轉換為**繁體中文（台灣用語）**。

不需要任何雲端 API、不用付費、沒有每月額度限制、不會把你的音檔上傳到任何地方。

## 功能特色

- 完全離線運算，音檔/影片長度沒有限制
- 自動將辨識結果轉換為繁體中文（台灣用語）
- 支援常見音訊/影片格式：mp3、wav、m4a、mp4、mov、mkv 等
- 可輸出多種格式：
  - `.srt` 字幕檔（可直接匯入 Premiere、DaVinci Resolve、CapCut 等剪輯軟體）
  - `.txt` 純文字逐字稿
  - `.docx` Word 文件
  - `.pdf` PDF 文件
- 可選擇「區分說話者」，在逐字稿標示「講者 1：…」「講者 2：…」（純 CPU、可離線、不需要 Hugging Face 帳號）
- 轉譯過程即時顯示進度、已處理時間與預估剩餘時間
- 現代化的圖形介面（[customtkinter](https://github.com/TomSchimansky/CustomTkinter)），自動跟隨系統的淺色／深色模式，不需要任何程式基礎即可使用
- 可打包成獨立執行檔（.exe / .app），分享給沒有裝 Python 的人使用
- 支援打包「離線分享版」，內含模型檔案，對方完全不需要網路連線

## 系統需求

- Python 3.9 以上（建議使用 python.org 的安裝版；macOS 內建的 Python 其 Tk 版本過舊，介面可能顯示異常）
- 沒有獨立顯卡（GPU）也能跑，純 CPU 運算（模型越大，速度越慢）
- 支援 Windows / macOS

## 快速開始

### 方法一：直接執行原始碼

```bash
git clone https://github.com/shirley89225/zh-tw-transcribe.git
cd zh-tw-transcribe
pip install -r requirements.txt
python3 transcribe_app.py
```

### 方法二：使用打包腳本（推薦給不熟悉命令列的使用者）

**Windows：**
1. 雙擊 `安裝(Windows).bat`（第一次使用需要，只需跑一次）
2. 雙擊 `啟動(Windows).bat` 開啟工具

**macOS：**
1. 在終端機執行 `chmod +x *.command` 給予腳本執行權限
2. 以右鍵「打開」執行 `安裝(Mac).command`（第一次使用需要，只需跑一次）
3. 以右鍵「打開」執行 `啟動(Mac).command` 開啟工具

> macOS 使用者第一次執行時，系統會顯示「無法確認開發者」的警告，這是正常現象，用右鍵「打開」再確認一次即可。

## 使用方式

1. 點「選擇檔案」，選擇要轉譯的音訊或影片檔
2. 選擇模型大小：
   - `tiny` / `base`：速度快，準確度較低，適合快速預覽
   - `small`：**建議一般使用**，速度與準確度平衡
   - `medium` / `large-v3`：準確度較高，但在沒有 GPU 的電腦上會明顯變慢
   - 台語專用模型：見下方「台語辨識」
3. 勾選想要輸出的檔案格式（可複選）
4. （選用）勾選「區分說話者」，並選擇「自動偵測人數」或指定人數
5. 按「開始轉譯」，過程中會顯示進度、已處理時間、預估剩餘時間
6. 完成後，勾選的格式都會產生在原始檔案的同一個資料夾裡

> 第一次使用某個模型大小時，需要網路連線下載模型檔案（tiny 約 75MB，large-v3 約 3GB），下載完成後即可離線使用。

## 台語辨識

除了 Whisper 官方的各種大小模型，也可以選擇台語專用的 **Breeze-ASR-26**。它是 [MediaTek Research](https://huggingface.co/MediaTek-Research/Breeze-ASR-26) 以 Whisper-large-v2 微調的台語辨識模型，採 Apache 2.0 授權。本工具載入的是第三方轉成 faster-whisper（CTranslate2）格式的版本 [weemed/Breeze-ASR-26-ct2](https://huggingface.co/weemed/Breeze-ASR-26-ct2)，第一次使用時會自動從 Hugging Face 下載（約 1.5GB）。

使用前請注意：

- **輸出的是華語漢字，不是台語正字。** 台語語音會被轉成意思相近的華語句子。官方在 30 筆測試音檔上的平均字元錯誤率約 30%，訓練資料為合成語音，遇到口音重或專業術語時可能更差，產出的字幕建議當作初稿並人工校對。
- **目前不支援客語。**
- 轉檔版是第三方製作，不是 MediaTek 官方釋出。
- 實際速度與準確度會因你的電腦與音檔而異，建議先用一小段自己的音檔試試看。

## 區分說話者

勾選後，程式會先用 Whisper 轉出文字，再用 [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 判斷每段時間是誰在講話，最後依時間重疊把文字分配給各位講者。講者依出場順序編號為「講者 1、講者 2…」，不會知道真實姓名。

- **SRT**：每一句字幕前面加上「講者 N：」
- **TXT / Word / PDF**：同一人連續講的句子合併成一段，段落開頭標示講者（Word 檔的講者名稱為粗體）

使用的模型（第一次使用時自動從 sherpa-onnx 的 GitHub 下載，約 35MB，存放在 `models/diarization/`，之後離線可用）：

- 切分：pyannote segmentation-3.0（MIT 授權）
- 聲紋：3D-Speaker CAM++ 中文模型（Apache 2.0 授權）

要做「離線分享版」時，可在「下載分享用模型」選單中選 `diarization` 一起下載。

使用建議與限制：

- **知道有幾個人時，手動指定人數比較準。** 自動偵測容易把同一個人分成好幾位，音檔越長越明顯。
- 指定的人數是上限：如果某位講者沒有分到任何文字，就不會出現在結果中。
- 很短的插話（例如「喔」「對對對」）常常無法從主講者分出來；兩人同時說話時，文字通常會歸給講比較久的那位。
- 處理時間約為語音辨識之外再多「音檔長度的 6～8%」（Apple M2 實測：10 分鐘音檔約 50 秒）。

## 打包成獨立執行檔

如果想要把這個工具分享給沒有安裝 Python 的人使用，可以打包成獨立的 `.exe`（Windows）或 `.app`（macOS）：

- **Windows：** 雙擊 `打包成執行檔(Windows).bat`
- **macOS：** 以右鍵「打開」執行 `打包成執行檔(Mac).command`

打包後的檔案會在 `dist` 資料夾裡。注意：PyInstaller 無法跨平台打包，Mac 只能包出 `.app`，Windows 只能包出 `.exe`，且 macOS 的 Apple Silicon（M 系列）與 Intel 晶片打包出的執行檔互不相容。

## 打包「離線分享版」（內含模型，對方不需連網）

1. 執行 `下載分享用模型(Mac).command` 或 `下載分享用模型(Windows).bat`，選擇要包進去的模型大小
2. 執行完成後會產生一個 `models` 資料夾
3. 打包成執行檔（如上）
4. 把 `models` 資料夾複製到 `dist` 資料夾裡，跟打包好的 App／執行檔放在**同一層**
5. 把 App（或 .exe）跟 `models` 資料夾一起壓縮分享

程式會自動偵測旁邊有沒有現成的 `models/<模型大小>` 資料夾，有的話優先離線使用，沒有的話才會嘗試連網下載。

## 技術細節

- 語音辨識：[faster-whisper](https://github.com/SYSTRAN/faster-whisper)（CTranslate2 實作，CPU 上比原版 Whisper 快很多）
- 說話者分離：[sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)（ONNX Runtime，純 CPU）
- 簡繁轉換：[OpenCC](https://github.com/BYVoid/OpenCC)（`s2twp` 設定，轉換為台灣慣用語）
- Word 文件產出：[python-docx](https://python-docx.readthedocs.io/)
- PDF 文件產出：[ReportLab](https://www.reportlab.com/)，會自動偵測系統上的中文字型（Windows：微軟正黑體；macOS：蘋方）

## 已知限制

- 沒有獨立顯卡時，較大的模型（medium / large-v3）在長音檔上會需要較長的處理時間
- PDF 輸出仰賴系統內建中文字型，若系統上找不到中文字型，PDF 中的中文可能無法正常顯示（建議改用 Word 或 SRT 格式）
- 目前輸出以繁體中文為主（程式會自動將簡體轉為繁體），沒有其他語言的翻譯選項
- 台語模型的輸出為華語漢字、準確度有限，且不支援客語，請參考「台語辨識」一節

## 授權

本專案採用 [MIT License](LICENSE)。
