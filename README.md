# 逐字稿 / SRT 轉譯工具（繁體中文・本機離線）

一個在**本機端**執行、**沒有時間長度限制**的語音轉文字工具。使用 [faster-whisper](https://github.com/SYSTRAN/faster-whisper)（OpenAI Whisper 的高效能版本）進行辨識，並自動將輸出轉換為**繁體中文（台灣用語）**。

不需要任何雲端 API、不用付費、沒有每月額度限制、不會把你的音檔上傳到任何地方。

> [!TIP]
> **Mac（M1／M2／M3／M4 等 Apple 晶片）使用者：可以直接下載 App，不用安裝 Python。**
>
> 1. 到 [**Releases 下載頁**](https://github.com/shirley89225/zh-tw-transcribe/releases/latest)，點 `zh-tw-transcribe-mac-arm64.zip` 下載
> 2. 雙擊解壓縮，把「逐字稿轉譯工具.app」拖進「應用程式」資料夾
> 3. 第一次打開會被 macOS 擋下（顯示「無法驗證開發者」）：到「系統設定 → 隱私權與安全性」，往下找到這個 App，按「**強制打開**」，之後就能直接雙擊使用
>
> 不確定自己的 Mac 是哪種晶片？點螢幕左上角的蘋果選單 →「關於這台 Mac」，「晶片」寫 Apple M 開頭就可以用。

> [!TIP]
> **Windows 10／11 使用者：也可以直接下載執行檔，不用安裝 Python。**
>
> 1. 到 [**Releases 下載頁**](https://github.com/shirley89225/zh-tw-transcribe/releases/latest)，點 `zh-tw-transcribe-windows-x64.zip` 下載
> 2. 在 ZIP 檔上按右鍵 →「**全部解壓縮**」→「解壓縮」（⚠️ 不要直接雙擊 ZIP 進去裡面執行）
> 3. 打開解壓縮出來的「逐字稿轉譯工具」資料夾，雙擊裡面的 **`逐字稿轉譯工具.exe`**
> 4. 第一次執行如果出現藍色的「Windows 已保護您的電腦」：點「**其他資訊**」→「**仍要執行**」
>
> ⚠️ `.exe` 必須和旁邊的 `_internal` 資料夾放在一起才能開啟，要搬家請**整個資料夾一起搬**。想從桌面開啟，請對 `.exe` 按右鍵 →「傳送到」→「桌面（建立捷徑）」。

> [!NOTE]
> **Intel 晶片的 Mac**，或想自己從原始碼安裝的人，請照下方「[下載與安裝](#下載與安裝第一次使用照著做就好)」的步驟。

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

- Windows 10 / 11，或 macOS（Apple M 系列或 Intel 晶片都可以）
- 不需要獨立顯卡，一般筆電就能跑（模型越大、速度越慢）
- 硬碟空間：程式本身很小，但辨識模型需要 0.1～3GB（依選擇的模型大小）
- 第一次安裝與第一次使用某個模型時需要網路，之後可以離線使用

## 下載與安裝（第一次使用，照著做就好）

整個流程只需要做一次，大約 10～20 分鐘（大部分時間在等下載）。**不需要會寫程式，也不需要打任何指令。**

### 步驟 1：下載這個工具

1. 在這個頁面上方，點綠色的 **`<> Code`** 按鈕
2. 選最下面的 **Download ZIP**
3. 下載完成後，把 ZIP 檔**解壓縮**：
   - **Windows：** 在 ZIP 檔上按右鍵 →「**全部解壓縮**」→「解壓縮」。⚠️ 不要直接雙擊 ZIP 進去裡面執行，程式會找不到檔案
   - **Mac：** 直接雙擊 ZIP 檔，旁邊就會出現解壓縮好的資料夾
4. 解壓縮後會得到一個叫 `zh-tw-transcribe-main` 的資料夾。建議把它搬到好找的地方（例如「文件」或桌面），之後都從這個資料夾開啟工具

### 步驟 2：安裝 Python（已經裝過的可以跳過）

這個工具需要 Python 才能執行，Python 是免費的。

**Windows：**

1. 到 [python.org/downloads](https://www.python.org/downloads/) 點黃色的 **Download Python** 按鈕
2. 打開下載的安裝檔
3. ⚠️ **最重要的一步：** 如果安裝畫面最下方有「**Add python.exe to PATH**」的選項，**一定要打勾**，再按「Install Now」。沒勾的話，之後的安裝腳本會說找不到 Python
4. 等它跑完，看到「Setup was successful」就可以關掉

**Mac：**

1. 到 [python.org/downloads](https://www.python.org/downloads/) 點黃色的 **Download Python** 按鈕
2. 打開下載的 `.pkg` 安裝檔，一路按「繼續」→「同意」→「安裝」，過程中會要求輸入 Mac 的登入密碼
3. 安裝完成後會跳出一個 Python 資料夾視窗，關掉即可

> Mac 本身附的 Python 版本太舊，介面可能顯示異常，請一定要從 python.org 另外安裝。

### 步驟 3：安裝工具需要的套件（只需要做一次）

打開步驟 1 解壓縮的資料夾：

- **Windows：** 雙擊 **`安裝(Windows).bat`**
- **Mac：** 雙擊 **`安裝(Mac).command`**

會跳出一個黑色（或白色）的文字視窗，開始自動下載安裝，**大約需要 3～10 分鐘**，期間畫面會一直跑出英文字，這是正常的。看到「**安裝完成！**」之後，按 Enter 關掉視窗。

> **第一次雙擊被系統擋下來？** 這是因為工具沒有向 Apple / Microsoft 付費註冊，是正常現象，照下面做一次就好：
>
> - **Windows** 出現藍色的「Windows 已保護您的電腦」：點「**其他資訊**」→「**仍要執行**」
> - **Mac** 出現「無法打開」或「Apple 無法驗證」：先按「完成」或「取消」關掉提示，打開「**系統設定**」→「**隱私權與安全性**」，往下捲到「安全性」區塊，會看到剛剛被擋的檔案名稱，點旁邊的「**強制打開**」（或「仍要打開」），輸入密碼確認即可。之後再雙擊就不會被擋了

### 步驟 4：開啟工具

- **Windows：** 雙擊 **`啟動(Windows).bat`**
- **Mac：** 雙擊 **`啟動(Mac).command`**（第一次一樣可能會被擋，處理方式同上）

稍等幾秒，就會出現「逐字稿轉譯工具」的視窗。之後每次要用，都只要做這一步。

> 開啟工具時，旁邊會同時出現一個文字視窗，**使用期間請不要關掉它**，關掉的話工具也會跟著關閉。用完直接關掉工具視窗就可以了。

### 常見問題

**Q：安裝腳本說「找不到 Python」？**
請回到步驟 2 安裝 Python。Windows 使用者如果已經裝了，通常是安裝時沒有勾「Add python.exe to PATH」。最簡單的解法：到「設定 → 應用程式」把 Python 解除安裝，再依步驟 2 重新安裝一次，這次記得打勾。裝好後要重新雙擊安裝腳本。

**Q：Mac 跳出「需要安裝命令列開發者工具」？**
按「取消」，然後依步驟 2 從 python.org 安裝 Python，再重新執行安裝腳本。

**Q：第一次按「開始轉譯」好像卡住很久？**
第一次使用某個模型大小時，工具會先下載模型檔（`small` 約 500MB，`large-v3` 約 3GB），網路慢的話可能要幾分鐘到十幾分鐘，請耐心等候，下面的辨識內容區會顯示目前在做什麼。下載過一次之後就不用再下載。

**Q：轉好的檔案在哪裡？**
跟你選的音檔或影片放在**同一個資料夾**，檔名會跟原檔一樣，例如 `會議錄音.srt`、`會議錄音_逐字稿.docx`。

**Q：要怎麼更新到新版？**
依步驟 1 重新下載 ZIP、解壓縮，然後重新執行一次步驟 3 的安裝腳本即可。舊的資料夾可以刪掉。

### 給熟悉命令列的使用者

```bash
git clone https://github.com/shirley89225/zh-tw-transcribe.git
cd zh-tw-transcribe
python3 -m pip install -r requirements.txt
python3 transcribe_app.py
```

需要 Python 3.9 以上（Windows 上把 `python3` 換成 `python`）。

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
- **macOS：** 雙擊 `打包成執行檔(Mac).command`

打包後的檔案會在 `dist` 資料夾裡：

- **Windows：** 執行檔在 `dist\逐字稿轉譯工具\逐字稿轉譯工具.exe`
- **macOS：** `dist/逐字稿轉譯工具.app`

> [!IMPORTANT]
> **Windows 版要搬到別處或分享時，請把 `逐字稿轉譯工具` 整個資料夾一起搬，不能只拿 `.exe`。** 程式需要旁邊的 `_internal` 資料夾，少了它就會出現找不到 `python3xx.dll` 的錯誤。想從桌面開啟，請對 `.exe` 按右鍵 →「傳送到」→「桌面（建立捷徑）」。

注意：PyInstaller 無法跨平台打包，Mac 只能包出 `.app`，Windows 只能包出 `.exe`，且 macOS 的 Apple Silicon（M 系列）與 Intel 晶片打包出的執行檔互不相容。

程式圖示是專案資料夾裡的 `icon.ico`（Windows）與 `icon.icns`（macOS）。想換成自己的圖示，用同名檔案取代後重新打包即可。

## 打包「離線分享版」（內含模型，對方不需連網）

1. 執行 `下載分享用模型(Mac).command` 或 `下載分享用模型(Windows).bat`，選擇要包進去的模型大小
2. 執行完成後會產生一個 `models` 資料夾
3. 打包成執行檔（如上）
4. 把 `models` 資料夾複製到跟執行檔**同一層**的位置：
   - **Windows：** 放進 `dist\逐字稿轉譯工具\` 裡，跟 `.exe` 和 `_internal` 並排
   - **macOS：** 放進 `dist/` 裡，跟 `.app` 並排
5. 壓縮分享：
   - **Windows：** 壓縮 `逐字稿轉譯工具` 整個資料夾
   - **macOS：** 把 `.app` 跟 `models` 資料夾一起壓縮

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
