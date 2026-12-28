# -*- coding: utf-8 -*-
"""
繁體中文逐字稿轉譯工具
- 使用 faster-whisper 在本機（CPU）跑語音辨識，無時間長度限制
- 自動將輸出轉換為繁體中文（台灣字形，不替換詞彙）
- 可輸出 .srt 字幕檔 / .txt 逐字稿 / .docx Word 檔 / .pdf 檔（以段落為單位並標示時間）
- 可輸出校對頁 .html，點文字就能播放那一段聲音
- 可選擇區分不同說話者（sherpa-onnx，純 CPU、可離線）
"""

import os
import sys
import time
import multiprocessing
import threading
import traceback
import datetime
import platform
import re
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox

try:
    import customtkinter as ctk
except ImportError:
    ctk = None

try:
    from faster_whisper import WhisperModel
except ImportError:
    WhisperModel = None

import review_page
import speaker_diarization as diar

try:
    from opencc import OpenCC
    _cc = OpenCC('s2tw')  # 只轉成台灣繁體字形；s2twp 會連詞彙一起換（支持→支援），改掉受訪者的原話
except Exception:
    _cc = None


def get_bundle_root():
    """回傳程式所在的根目錄：
    - 開發模式（直接跑 .py）：這個檔案所在的資料夾
    - 打包後的 App：.app 檔案「所在」的那個資料夾（不是 App 內部）
    """
    if getattr(sys, "frozen", False):
        exe_path = os.path.abspath(sys.executable)
        parts = exe_path.split(os.sep)
        for i, part in enumerate(parts):
            if part.endswith(".app"):
                return os.sep.join(parts[:i]) or os.sep
        return os.path.dirname(exe_path)
    return os.path.dirname(os.path.abspath(__file__))


def set_window_icon(root):
    """設定 Windows 視窗左上角與工作列的圖示（macOS 使用 .app 本身的圖示）"""
    if sys.platform != "win32":
        return
    # 打包後 icon.ico 會跟程式碼一起放在 _internal 裡，所以不能用 get_bundle_root()
    icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
    try:
        root.iconbitmap(icon_path)
    except tk.TclError:
        pass  # 圖示載入失敗不影響使用


def find_local_model(model_size):
    """檢查旁邊有沒有事先下載好的離線模型資料夾（models/<model_size>）"""
    candidate = os.path.join(get_bundle_root(), "models", model_size)
    if os.path.isdir(candidate) and os.path.isfile(os.path.join(candidate, "model.bin")):
        return candidate
    return None


# (代號, 下拉選單顯示名稱, 說明文字)
MODEL_OPTIONS = [
    ("tiny", "tiny", "最快，準確度較低，適合快速預覽"),
    ("base", "base", "速度快，準確度普通"),
    ("small", "small（建議）", "速度與準確度平衡，沒有顯卡的話建議先從這個開始"),
    ("medium", "medium", "較準確，在沒有顯卡的電腦上會慢不少"),
    ("large-v3", "large-v3", "最準確，沒有顯卡時非常慢，長音檔請有耐心"),
    ("breeze-taigi", "台語 Breeze-ASR-26", "台語專用，輸出為華語漢字（約 1.5GB），建議輸出後人工校對"),
]
MODEL_BY_LABEL = {label: key for key, label, _ in MODEL_OPTIONS}
MODEL_DESC = {key: desc for key, _, desc in MODEL_OPTIONS}

CUSTOM_MODEL_REPOS = {
    "breeze-taigi": "weemed/Breeze-ASR-26-ct2",  # 第三方將 MediaTek Breeze-ASR-26 轉為 faster-whisper 格式
}

def resolve_model_source(model_key):
    """決定模型從哪裡載入。回傳 (載入路徑或名稱, 是否為本機離線資料夾)。
    優先使用旁邊 models/<model_key> 的離線模型，沒有才用名稱（會連網下載）。"""
    local_dir = find_local_model(model_key)
    if local_dir:
        return local_dir, True
    return CUSTOM_MODEL_REPOS.get(model_key, model_key), False




SPEAKER_AUTO = "自動偵測人數"
SPEAKER_COUNT_OPTIONS = [SPEAKER_AUTO] + [f"{n} 人" for n in range(2, 11)]


def get_models_root():
    return os.path.join(get_bundle_root(), "models")


# 介面文字顏色：(淺色模式, 深色模式)，customtkinter 會依系統外觀自動切換
MUTED = ("#6b7280", "#9ca3af")
TEXT = ("#111827", "#f3f4f6")



def to_traditional(text: str) -> str:
    if _cc is None:
        return text
    try:
        return _cc.convert(text)
    except Exception:
        return text


def format_timestamp(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    td = datetime.timedelta(seconds=seconds)
    total_ms = int(td.total_seconds() * 1000)
    hours, rem = divmod(total_ms, 3600000)
    minutes, rem = divmod(rem, 60000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def format_duration(seconds: float) -> str:
    """把秒數格式化成人看得懂的 mm:ss 或 h:mm:ss"""
    if seconds is None or seconds < 0:
        seconds = 0
    seconds = int(round(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def find_cjk_font():
    """嘗試在系統上找到可以顯示中文的字型檔，回傳 (路徑, ttc子字型索引或None)"""
    system = platform.system()
    candidates = []
    if system == "Darwin":
        candidates = [
            ("/System/Library/Fonts/PingFang.ttc", 0),
            ("/System/Library/Fonts/STHeiti Light.ttc", 0),
            ("/System/Library/Fonts/Supplemental/Songti.ttc", 0),
            ("/Library/Fonts/Arial Unicode.ttf", None),
        ]
    elif system == "Windows":
        windir = os.environ.get("WINDIR", "C:\\Windows")
        fonts_dir = os.path.join(windir, "Fonts")
        candidates = [
            (os.path.join(fonts_dir, "msjh.ttc"), 0),
            (os.path.join(fonts_dir, "mingliu.ttc"), 0),
            (os.path.join(fonts_dir, "kaiu.ttf"), None),
            (os.path.join(fonts_dir, "simsun.ttc"), 0),
        ]
    else:
        candidates = [
            ("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 0),
            ("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc", 0),
        ]
    for path, idx in candidates:
        if os.path.isfile(path):
            return path, idx
    return None, None


def labeled_text(seg):
    """有區分說話者時，在每段文字前面加上「講者 N：」"""
    if "speaker" in seg:
        return f"{diar.speaker_label(seg['speaker'])}：{seg['text']}"
    return seg["text"]


QUESTION_END = ("？", "?")
SENTENCE_END = tuple("。！？!?…")
FULLWIDTH_PUNCT = tuple("。！？…，、；：")
HALFWIDTH_PUNCT = tuple(",.!?;:")

# 沒有這句提示時，模型常常整段不加標點，分段就沒有依據
PUNCTUATION_PROMPT = "以下是一段訪談的逐字稿，內容使用繁體中文，並加上完整的標點符號。"

_HALF_TO_FULL = str.maketrans(",?!;:", "，？！；：")


def clean_text(text):
    """轉成繁體，並把中文字後面的半形標點換成全形"""
    text = to_traditional(text.strip())
    return re.sub(r"(?<=[\u4e00-\u9fff])[,?!;:]", lambda m: m.group().translate(_HALF_TO_FULL), text)


# 短句規則：模型一次可能吐出二三十秒的長句，依標點切短，點擊播放與字幕才好用
CLAUSE_MIN_CHARS = 6
CLAUSE_MAX_CHARS = 24      # 沒有標點又超過這個長度，就從停頓最久的地方切開
CLAUSE_MIN_PAUSE = 0.12


def _split_long_clause(words):
    if sum(len(w[2].strip()) for w in words) <= CLAUSE_MAX_CHARS:
        return [words]
    best, best_gap = None, CLAUSE_MIN_PAUSE
    left, total = 0, sum(len(w[2].strip()) for w in words)
    for i in range(1, len(words)):
        left += len(words[i - 1][2].strip())
        gap = words[i][0] - words[i - 1][1]
        if gap >= best_gap and left >= CLAUSE_MIN_CHARS and total - left >= CLAUSE_MIN_CHARS:
            best, best_gap = i, gap
    if best is None:
        return [words]
    return _split_long_clause(words[:best]) + _split_long_clause(words[best:])


def split_segment(start, end, text, words):
    """words：[(start, end, 文字), ...]。回傳 [{start, end, text, words}, ...]"""
    if not words:
        text = clean_text(text)
        return [{"start": start, "end": end, "text": text, "words": []}] if text else []
    clauses, current, length = [], [], 0
    for word in words:
        current.append(word)
        length += len(word[2].strip())
        token = word[2].strip()
        # 英文與數字裡的 , . : 不是斷句（例如 1,000、3.5）
        ends = token.endswith(FULLWIDTH_PUNCT) or (
            token.endswith(HALFWIDTH_PUNCT) and not token[:-1].isascii()
        )
        if ends and (length >= CLAUSE_MIN_CHARS or token.endswith(SENTENCE_END)):
            clauses.append(current)
            current, length = [], 0
    if current:
        clauses.append(current)
    out = []
    for clause in clauses:
        for part in _split_long_clause(clause):
            part_text = clean_text("".join(w[2] for w in part))
            if part_text:
                out.append({"start": float(part[0][0]), "end": float(part[-1][1]),
                            "text": part_text, "words": part})
    return out


# 分段規則：依「換人講話、停頓、標點、長度」把短句合併成段落
# 長度以字數計算；講話慢時改用時間換算（1 秒算 5 個字），避免一段涵蓋太久
PARA_PAUSE = 1.5           # 停頓超過幾秒就換段
PARA_MIN_SIZE = 40         # 段落太短時，即使有停頓也先不換段（換人講話、問句除外）
PARA_TARGET_SIZE = 100     # 超過這個長度後，遇到句號或小停頓就換段
PARA_SMALL_PAUSE = 0.6
PARA_LONG_SIZE = 170       # 超過這個長度後，遇到逗號也換段
PARA_MAX_SIZE = 220        # 超過這個長度就一定換段
CHARS_PER_SECOND = 5


def separator(prev_text, text):
    """兩個短句之間要不要空格：前一句結尾沒有標點時用空格隔開"""
    if not prev_text or prev_text.endswith(FULLWIDTH_PUNCT):
        return ""
    if prev_text.endswith(HALFWIDTH_PUNCT) and not text[:1].isascii():
        return ""
    return " "


def join_segments(segments):
    """把同一段的短句接成一段文字"""
    out = ""
    for seg in segments:
        out += separator(out, seg["text"]) + seg["text"]
    return out


def _starts_new_paragraph(group, seg):
    prev = group[-1]
    if seg.get("missing") or prev.get("missing"):  # 漏字提醒自成一段
        return True
    if seg.get("speaker") != prev.get("speaker"):
        return True
    chars = sum(len(g["text"]) for g in group)
    size = max(chars, (prev["end"] - group[0]["start"]) * CHARS_PER_SECOND)
    gap = seg["start"] - prev["end"]
    # 問句後停頓，通常是輪到受訪者回答，再短也換段
    if gap >= PARA_PAUSE and (size >= PARA_MIN_SIZE or prev["text"].endswith(QUESTION_END)):
        return True
    if size >= PARA_TARGET_SIZE and (gap >= PARA_SMALL_PAUSE or prev["text"].endswith(SENTENCE_END)):
        return True
    if size >= PARA_LONG_SIZE and prev["text"].endswith(FULLWIDTH_PUNCT + HALFWIDTH_PUNCT):
        return True
    return size >= PARA_MAX_SIZE


def build_paragraphs(segments_data):
    """把短句合併成段落，回傳 [{start, speaker_label, segments, missing}, ...]"""
    groups = []
    for seg in segments_data:
        if not groups or _starts_new_paragraph(groups[-1], seg):
            groups.append([])
        groups[-1].append(seg)
    return [
        {
            "start": g[0]["start"],
            "speaker_label": diar.speaker_label(g[0]["speaker"]) if "speaker" in g[0] else None,
            "segments": g,
            "missing": bool(g[0].get("missing")),
        }
        for g in groups
    ]


# 漏字提醒：有人說話、卻沒有轉出文字的地方
MISSING_MIN_SECONDS = 3.0   # 漏掉的說話時間超過幾秒才提醒（太短的多半是語助詞或雜音）
MISSING_IGNORE_SECONDS = 0.3  # 句子頭尾時間對不齊留下的零碎片段，不算漏字
MISSING_SPLIT_SILENCE = 5.0  # 中間安靜超過幾秒，就當成兩處分開提醒


def find_missing(segments_data, speech):
    """speech：[(start, end), ...] 偵測到有人說話的時間（秒，依時間排序）
    回傳沒有對應文字的地方，格式跟一般短句相同，另外帶有 missing=True。"""
    # 從說話時間扣掉已經有文字的時間
    uncovered = []
    texts = sorted((seg["start"], seg["end"]) for seg in segments_data)
    for start, end in speech:
        for t_start, t_end in texts:
            if t_end <= start:
                continue
            if t_start >= end:
                break
            if t_start > start:
                uncovered.append((start, t_start))
            start = max(start, t_end)
        if start < end:
            uncovered.append((start, end))

    # 相鄰的合併成一處；中間隔著文字或安靜太久就分開
    spots = []
    for start, end in uncovered:
        if end - start < MISSING_IGNORE_SECONDS:
            continue
        if spots:
            last = spots[-1]
            has_text = any(t_start < start and t_end > last["end"] for t_start, t_end in texts)
            if not has_text and start - last["end"] < MISSING_SPLIT_SILENCE:
                last["end"] = end
                last["seconds"] += end - start
                continue
        spots.append({"start": start, "end": end, "seconds": end - start})
    return [
        {
            "start": s["start"], "end": s["end"], "missing": True,
            "text": f"（此處約 {s['seconds']:.0f} 秒有說話聲但未辨識出文字，請重聽）",
        }
        for s in spots if s["seconds"] >= MISSING_MIN_SECONDS
    ]


def detect_speech(audio, sampling_rate=16000):
    """用語音偵測（VAD）找出音檔裡有人說話的時間"""
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    options = VadOptions(min_silence_duration_ms=500, speech_pad_ms=0)
    chunks = get_speech_timestamps(audio, options, sampling_rate=sampling_rate)
    return [(c["start"] / sampling_rate, c["end"] / sampling_rate) for c in chunks]


def format_clock(seconds: float) -> str:
    """段落開頭的時間 HH:MM:SS（無條件捨去，回頭找音檔時不會錯過開頭）"""
    return format_timestamp(seconds).split(",")[0]


def save_srt(path, segments_data):
    lines = []
    # 漏字提醒是給校稿的人看的，不放進字幕
    subtitles = [seg for seg in segments_data if not seg.get("missing")]
    for i, seg in enumerate(subtitles, start=1):
        lines.append(f"{i}\n{format_timestamp(seg['start'])} --> {format_timestamp(seg['end'])}\n{labeled_text(seg)}\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def save_txt(path, segments_data):
    blocks = []
    for para in build_paragraphs(segments_data):
        label = f"{para['speaker_label']}：" if para["speaker_label"] else ""
        blocks.append(f"[{format_clock(para['start'])}] {label}{join_segments(para['segments'])}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(blocks) + "\n")


def save_docx(path, title, segments_data):
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.oxml.ns import qn

    doc = Document()

    def set_cjk(run, font_name="微軟正黑體", size=12):
        run.font.size = Pt(size)
        run.font.name = font_name
        run._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)

    heading = doc.add_paragraph()
    run = heading.add_run(title)
    set_cjk(run, size=16)
    run.bold = True

    doc.add_paragraph()

    for para in build_paragraphs(segments_data):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(10)
        stamp = p.add_run(f"[{format_clock(para['start'])}] ")
        set_cjk(stamp, size=10)
        stamp.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
        if para["speaker_label"]:
            label = p.add_run(f"{para['speaker_label']}：")
            set_cjk(label, size=12)
            label.bold = True
        r = p.add_run(join_segments(para["segments"]))
        set_cjk(r, size=12)
        if para["missing"]:
            r.font.color.rgb = RGBColor(0xB4, 0x23, 0x18)

    doc.save(path)


def save_pdf(path, title, segments_data):
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    font_path, subfont_index = find_cjk_font()
    font_name = "Helvetica"
    if font_path:
        try:
            if subfont_index is not None:
                pdfmetrics.registerFont(TTFont("CJKFont", font_path, subfontIndex=subfont_index))
            else:
                pdfmetrics.registerFont(TTFont("CJKFont", font_path))
            font_name = "CJKFont"
        except Exception:
            font_name = "Helvetica"

    doc = SimpleDocTemplate(
        path, pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
    )
    title_style = ParagraphStyle("title", fontName=font_name, fontSize=16, leading=22, spaceAfter=14)
    body_style = ParagraphStyle("body", fontName=font_name, fontSize=11, leading=18, spaceAfter=8)

    def esc(t):
        return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    story = [Paragraph(esc(title), title_style), Spacer(1, 6)]
    for para in build_paragraphs(segments_data):
        label = f"{para['speaker_label']}：" if para["speaker_label"] else ""
        text = esc(label + join_segments(para["segments"]))
        if para["missing"]:
            text = f'<font color="#b42318">{text}</font>'
        story.append(Paragraph(
            f'<font size="9" color="#6b7280">[{format_clock(para["start"])}]</font> {text}', body_style
        ))
    doc.build(story)

    if font_name == "Helvetica":
        return False  # 沒找到中文字型，PDF 裡的中文可能無法正確顯示
    return True


def save_review_page(media_path, base, title, segments_data, log):
    """產生校對頁；瀏覽器不能播的格式會另外轉一份音檔。回傳產生的檔案清單（校對頁在最前面）。"""
    audio_path = media_path
    files = [base + "_校對頁.html"]
    if review_page.needs_conversion(media_path):
        log("這個檔案格式無法在瀏覽器播放，另外轉一份校對用的音檔...")
        audio_path = base + review_page.CONVERTED_SUFFIX
        review_page.convert_to_m4a(media_path, audio_path)
        files.append(audio_path)
    review_page.save_review_html(
        files[0], title, build_paragraphs(segments_data), audio_path, format_clock, separator
    )
    return files


def open_file(path):
    """用系統預設程式開啟檔案"""
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


class TranscribeApp:
    def __init__(self, root):
        self.root = root
        root.title("逐字稿轉譯工具")
        root.geometry("760x900")
        root.minsize(700, 800)

        self.filepath = ""
        self.model_key = "small"
        self.fmt_srt = tk.BooleanVar(value=True)
        self.fmt_txt = tk.BooleanVar(value=True)
        self.fmt_docx = tk.BooleanVar(value=False)
        self.fmt_pdf = tk.BooleanVar(value=False)
        self.fmt_html = tk.BooleanVar(value=True)
        self.review_path = None  # 最近一次產生的校對頁
        self.diar_on = tk.BooleanVar(value=False)  # 區分說話者，預設關閉
        self.is_running = False

        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(5, weight=1)  # 最下面的辨識內容區會隨視窗伸縮

        # 標題
        header = ctk.CTkFrame(root, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=28, pady=(24, 6))
        ctk.CTkLabel(header, text="逐字稿轉譯工具", font=ctk.CTkFont(size=28, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(
            header, text="本機離線辨識 ・ 繁體中文輸出 ・ 沒有時間長度限制",
            font=ctk.CTkFont(size=13), text_color=MUTED,
        ).pack(anchor="w", pady=(2, 0))

        # 1. 選擇檔案
        card1 = self._card(1, "1　選擇音訊或影片檔案")
        row = ctk.CTkFrame(card1, fg_color="transparent")
        row.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 16))
        row.grid_columnconfigure(1, weight=1)
        self.choose_btn = ctk.CTkButton(row, text="選擇檔案", width=110, command=self.choose_file)
        self.choose_btn.grid(row=0, column=0, sticky="w")
        self.file_label = ctk.CTkLabel(
            row, text="尚未選擇檔案", anchor="w", justify="left", text_color=MUTED, wraplength=520,
        )
        self.file_label.grid(row=0, column=1, sticky="ew", padx=(14, 0))

        # 2. 選擇模型
        card2 = self._card(2, "2　選擇辨識模型")
        self.model_menu = ctk.CTkOptionMenu(
            card2, values=[label for _, label, _ in MODEL_OPTIONS],
            command=self.on_model_change, width=300, dynamic_resizing=False,
        )
        self.model_menu.set(next(label for key, label, _ in MODEL_OPTIONS if key == self.model_key))
        self.model_menu.grid(row=1, column=0, sticky="w", padx=18)
        self.model_hint = ctk.CTkLabel(
            card2, text=MODEL_DESC[self.model_key], anchor="w", justify="left",
            text_color=MUTED, wraplength=640,
        )
        self.model_hint.grid(row=2, column=0, sticky="ew", padx=18, pady=(8, 16))

        # 3. 輸出格式
        card3 = self._card(3, "3　輸出格式（可複選）")
        fmt_grid = ctk.CTkFrame(card3, fg_color="transparent")
        fmt_grid.grid(row=1, column=0, sticky="w", padx=18, pady=(0, 6))
        formats = [
            ("校對頁（點文字播放聲音）", self.fmt_html),
            ("SRT 字幕檔（剪輯用）", self.fmt_srt),
            ("純文字逐字稿 .txt", self.fmt_txt),
            ("Word 文件 .docx", self.fmt_docx),
            ("PDF 文件 .pdf", self.fmt_pdf),
        ]
        for i, (text, var) in enumerate(formats):
            ctk.CTkCheckBox(fmt_grid, text=text, variable=var, onvalue=True, offvalue=False).grid(
                row=i // 3, column=i % 3, sticky="w", padx=(0, 24), pady=5
            )

        # 區分說話者（放在輸出格式卡片裡，避免視窗在小螢幕上放不下）
        diar_row = ctk.CTkFrame(card3, fg_color="transparent")
        diar_row.grid(row=2, column=0, sticky="w", padx=18, pady=(0, 14))
        self.diar_check = ctk.CTkCheckBox(
            diar_row, text="區分說話者（標示講者 1、講者 2…）", variable=self.diar_on,
            onvalue=True, offvalue=False, command=self.on_diar_toggle,
        )
        self.diar_check.grid(row=0, column=0, sticky="w", padx=(0, 14))
        self.speaker_menu = ctk.CTkOptionMenu(
            diar_row, values=SPEAKER_COUNT_OPTIONS, width=140, dynamic_resizing=False,
        )
        self.speaker_menu.set(SPEAKER_AUTO)
        self.speaker_menu.grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(
            diar_row, text="已知人數時手動指定較準", text_color=MUTED, font=ctk.CTkFont(size=12),
        ).grid(row=0, column=2, sticky="w", padx=(10, 0))
        self.on_diar_toggle()

        # 開始按鈕、進度、狀態
        action = ctk.CTkFrame(root, fg_color="transparent")
        action.grid(row=4, column=0, sticky="ew", padx=28, pady=(10, 2))
        action.grid_columnconfigure(0, weight=1)
        self.start_btn = ctk.CTkButton(
            action, text="開始轉譯", height=46, corner_radius=12,
            font=ctk.CTkFont(size=16, weight="bold"), command=self.start_transcription,
        )
        self.start_btn.grid(row=0, column=0, sticky="ew")
        self.progress = ctk.CTkProgressBar(action, height=10)
        self.progress.set(0)
        self.progress.grid(row=1, column=0, sticky="ew", pady=(14, 6))
        self.status_label = ctk.CTkLabel(action, text="", anchor="w", text_color=MUTED)
        self.status_label.grid(row=2, column=0, sticky="ew")

        # 辨識內容
        log_frame = ctk.CTkFrame(root, fg_color="transparent")
        log_frame.grid(row=5, column=0, sticky="nsew", padx=28, pady=(10, 24))
        log_frame.grid_columnconfigure(0, weight=1)
        log_frame.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(log_frame, text="辨識內容", font=ctk.CTkFont(size=15, weight="bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )
        self.review_btn = ctk.CTkButton(
            log_frame, text="開啟校對頁", width=110, state="disabled", command=self.open_review,
        )
        self.review_btn.grid(row=0, column=0, sticky="e", pady=(0, 6))
        self.log_box = ctk.CTkTextbox(log_frame, corner_radius=12, wrap="word", font=ctk.CTkFont(size=13))
        self.log_box.grid(row=1, column=0, sticky="nsew")
        self.log_box.configure(state="disabled")

    def _card(self, row, title):
        card = ctk.CTkFrame(self.root, corner_radius=14)
        card.grid(row=row, column=0, sticky="ew", padx=28, pady=8)
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=15, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=18, pady=(14, 8)
        )
        return card

    # ---- 以下方法可能從背景執行緒呼叫，一律交給主執行緒更新視窗 ----
    def _ui(self, fn):
        try:
            self.root.after(0, fn)
        except Exception:
            pass

    def log(self, msg: str):
        self._ui(lambda m=msg: self._append_log(m))

    def _append_log(self, msg: str):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def set_status(self, msg: str):
        self._ui(lambda m=msg: self.status_label.configure(text=m))

    def set_progress(self, fraction: float):
        self._ui(lambda f=fraction: self.progress.set(max(0.0, min(1.0, f))))

    def set_progress_indeterminate(self, on: bool):
        def apply():
            if on:
                self.progress.configure(mode="indeterminate")
                self.progress.start()
            else:
                self.progress.stop()
                self.progress.configure(mode="determinate")
                self.progress.set(1)
        self._ui(apply)

    def finish_ui(self):
        def apply():
            self.is_running = False
            self.start_btn.configure(state="normal", text="開始轉譯")
            self.choose_btn.configure(state="normal")
            self.model_menu.configure(state="normal")
            self.diar_check.configure(state="normal")
            self.on_diar_toggle()
            self.review_btn.configure(state="normal" if self.review_path else "disabled")
        self._ui(apply)

    # ---- 使用者操作 ----
    def on_diar_toggle(self):
        self.speaker_menu.configure(state="normal" if self.diar_on.get() else "disabled")

    def open_review(self):
        if not self.review_path or not os.path.isfile(self.review_path):
            messagebox.showwarning("提醒", "找不到校對頁檔案，可能已經被移動或刪除")
            return
        open_file(self.review_path)

    def selected_num_speakers(self):
        """回傳 None（不區分）、0（自動偵測）或指定人數"""
        if not self.diar_on.get():
            return None
        value = self.speaker_menu.get()
        if value == SPEAKER_AUTO:
            return 0
        return int(value.split()[0])

    def on_model_change(self, label: str):
        self.model_key = MODEL_BY_LABEL.get(label, "small")
        self.model_hint.configure(text=MODEL_DESC.get(self.model_key, ""))

    def choose_file(self):
        path = filedialog.askopenfilename(
            title="選擇音訊或影片檔案",
            filetypes=[
                ("音訊/影片檔", "*.mp3 *.wav *.m4a *.mp4 *.mov *.mkv *.flac *.aac *.wma *.avi"),
                ("所有檔案", "*.*"),
            ],
        )
        if path:
            self.filepath = path
            self.file_label.configure(text=path, text_color=TEXT)

    def start_transcription(self):
        if self.is_running:
            return
        path = self.filepath
        if not path or not os.path.isfile(path):
            messagebox.showwarning("提醒", "請先選擇有效的音訊或影片檔案")
            return
        formats = {
            "html": self.fmt_html.get(),
            "srt": self.fmt_srt.get(),
            "txt": self.fmt_txt.get(),
            "docx": self.fmt_docx.get(),
            "pdf": self.fmt_pdf.get(),
        }
        if not any(formats.values()):
            messagebox.showwarning("提醒", "請至少勾選一種輸出格式")
            return
        num_speakers = self.selected_num_speakers()
        if num_speakers is not None and not diar.is_available():
            messagebox.showerror(
                "缺少套件",
                "找不到 sherpa-onnx，無法區分說話者。\n請重新執行「安裝」腳本，或先取消勾選「區分說話者」。",
            )
            return
        if WhisperModel is None:
            messagebox.showerror(
                "缺少套件",
                "找不到 faster-whisper，請先執行「安裝」腳本完成環境設定。",
            )
            return

        self.is_running = True
        self.review_path = None
        self.review_btn.configure(state="disabled")
        self.start_btn.configure(state="disabled", text="轉譯中，請稍候...")
        self.choose_btn.configure(state="disabled")
        self.model_menu.configure(state="disabled")
        self.diar_check.configure(state="disabled")
        self.speaker_menu.configure(state="disabled")
        self.progress.configure(mode="determinate")
        self.progress.set(0)
        self.set_status("準備中...")
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

        t = threading.Thread(
            target=self._run_transcription, args=(path, self.model_key, formats, num_speakers), daemon=True
        )
        t.start()

    def _apply_diarization(self, audio, segments_data, models_root, num_speakers, asr_share):
        mode = "自動偵測人數" if num_speakers == 0 else f"指定 {num_speakers} 人"
        self.log(f"\n語音辨識完成，開始區分說話者（{mode}）...")
        self.set_status("區分說話者中...")
        t0 = time.time()

        def on_progress(fraction):
            self.set_progress(asr_share + (1 - asr_share) * fraction)
            self.set_status(f"區分說話者中 {fraction * 100:.0f}%")

        turns = diar.run_diarization(
            audio, models_root, num_speakers=num_speakers or None, progress=on_progress
        )
        labeled = diar.assign_speakers(segments_data, turns)
        for seg in labeled:
            seg["text"] = clean_text(seg["text"])
        found = len({seg["speaker"] for seg in labeled})
        self.log(f"說話者分離完成（花費 {format_duration(time.time() - t0)}），共標示 {found} 位講者：\n")
        for seg in labeled:
            self.log(f"[{format_clock(seg['start'])}] {labeled_text(seg)}")
        return labeled

    def _mark_missing(self, audio, segments_data):
        """在有說話聲卻沒有文字的地方插入提醒。檢查失敗時不影響逐字稿輸出。"""
        self.set_status("檢查有沒有漏字中...")
        try:
            missing = find_missing(segments_data, detect_speech(audio, diar.SAMPLE_RATE))
        except Exception as e:
            self.log(f"漏字檢查失敗，逐字稿不會標示漏字：{e}")
            return segments_data
        if not missing:
            return segments_data
        self.log(f"\n提醒：有 {len(missing)} 處偵測到說話聲但沒有轉出文字，已在逐字稿中標示：")
        for seg in missing:
            self.log(f"[{format_clock(seg['start'])}] {seg['text']}")
        return sorted(segments_data + missing, key=lambda seg: seg["start"])

    def _prepare_diarization(self):
        """確認說話者分離模型存在，沒有就下載。失敗時丟出讓使用者看得懂的錯誤。"""
        models_root = get_models_root()
        if diar.models_ready(models_root):
            return models_root
        self.set_status("下載說話者分離模型中...")
        self.log("第一次使用「區分說話者」，需要下載模型（約 35MB）...")
        try:
            diar.download_models(models_root, log=self.log)
        except Exception as e:
            raise RuntimeError(
                f"說話者分離模型下載失敗：{e}\n"
                "請確認網路連線後再試一次，或先取消勾選「區分說話者」。"
            ) from e
        self.log(f"模型已存到：{os.path.join(models_root, diar.DIARIZATION_DIR_NAME)}")
        return models_root

    def _run_transcription(self, path, model_key, formats, num_speakers=None):
        use_diar = num_speakers is not None
        # 有區分說話者時，語音辨識佔進度條前 85%，說話者分離佔後 15%
        asr_share = 0.85 if use_diar else 1.0
        try:
            self.log(f"讀取檔案：{path}")

            diar_root = self._prepare_diarization() if use_diar else None
            self.set_status("讀取音訊中...")
            from faster_whisper.audio import decode_audio
            # 只解碼一次，語音辨識、說話者分離與漏字檢查共用同一份 16kHz 音訊
            audio_input = decode_audio(path, sampling_rate=diar.SAMPLE_RATE)

            self.set_status("載入模型中...")

            source, is_local = resolve_model_source(model_key)
            if is_local:
                self.log(f"偵測到內建離線模型，直接使用：{source}")
                model = WhisperModel(source, device="cpu", compute_type="int8", local_files_only=True)
            else:
                self.log(f"載入模型：{source}（第一次使用會需要網路下載模型，請耐心等候）")
                model = WhisperModel(source, device="cpu", compute_type="int8")

            if model_key == "breeze-taigi":
                self.log("提醒：此模型會把台語轉成「意思相近的華語漢字」，不是台語正字，建議輸出後人工校對。")

            self.log("開始辨識語音內容...")
            segments, info = model.transcribe(
                audio_input,
                language="zh",
                task="transcribe",
                vad_filter=True,
                vad_parameters=dict(min_silence_duration_ms=500),
                # 台語模型是另外訓練的，沒有驗證過提示的效果，維持原本做法
                initial_prompt=None if model_key == "breeze-taigi" else PUNCTUATION_PROMPT,
                word_timestamps=True,  # 句子的起訖時間才會準確，分段（看停頓）、播放、區分說話者都需要
            )

            total_duration = getattr(info, "duration", None)
            if total_duration:
                self.log(f"音檔總長度：約 {format_duration(total_duration)}")
            else:
                self.log("提醒：無法取得音檔總長度，進度百分比可能無法顯示，但仍會顯示已處理時間。")
                self.set_progress_indeterminate(True)

            segments_data = []
            start_time = time.time()

            for seg in segments:
                words = [(w.start, w.end, w.word) for w in (seg.words or [])]
                clauses = split_segment(seg.start, seg.end, seg.text, words)
                if not clauses:
                    continue
                segments_data.extend(clauses)
                for clause in clauses:
                    self.log(f"[{format_clock(clause['start'])}] {clause['text']}")

                elapsed = time.time() - start_time
                if total_duration and elapsed > 0:
                    percent = min(100, (seg.end / total_duration) * 100)
                    self.set_progress(percent / 100 * asr_share)
                    speed = seg.end / elapsed if elapsed > 0 else 0
                    remaining_audio = max(0, total_duration - seg.end)
                    eta = remaining_audio / speed if speed > 0 else None
                    status = ("語音辨識 " if use_diar else "") + f"進度 {percent:.0f}% ・ 已處理 {format_duration(seg.end)} / {format_duration(total_duration)}"
                    if eta is not None:
                        status += f" ・ 預估剩餘 {format_duration(eta)}"
                    self.set_status(status)
                else:
                    self.set_status(f"已處理音檔時間 {format_duration(seg.end)}（總長度未知，無法估計剩餘時間）")

            if not total_duration:
                self.set_progress_indeterminate(False)

            if use_diar and segments_data:
                segments_data = self._apply_diarization(
                    audio_input, segments_data, diar_root, num_speakers, asr_share
                )

            if segments_data:
                segments_data = self._mark_missing(audio_input, segments_data)

            if not segments_data:
                self.log("沒有辨識出任何內容，請確認檔案是否有語音。")
                self.set_status("完成，但沒有辨識到內容")
            else:
                self.set_progress(1.0)
                base, _ = os.path.splitext(path)
                title = os.path.basename(base)
                saved_files = []

                if formats["srt"]:
                    srt_path = base + ".srt"
                    save_srt(srt_path, segments_data)
                    saved_files.append(srt_path)

                if formats["txt"]:
                    txt_path = base + "_逐字稿.txt"
                    save_txt(txt_path, segments_data)
                    saved_files.append(txt_path)

                if formats["docx"]:
                    try:
                        docx_path = base + "_逐字稿.docx"
                        save_docx(docx_path, title, segments_data)
                        saved_files.append(docx_path)
                    except Exception as e:
                        self.log(f"Word 檔產生失敗：{e}")

                if formats["pdf"]:
                    try:
                        pdf_path = base + "_逐字稿.pdf"
                        font_ok = save_pdf(pdf_path, title, segments_data)
                        saved_files.append(pdf_path)
                        if not font_ok:
                            self.log("提醒：系統上找不到中文字型，PDF 中的中文可能無法正常顯示。")
                    except Exception as e:
                        self.log(f"PDF 檔產生失敗：{e}")

                if formats["html"]:
                    try:
                        self.set_status("產生校對頁中...")
                        review_files = save_review_page(path, base, title, segments_data, self.log)
                        saved_files.extend(review_files)
                        self.review_path = review_files[0]
                    except Exception as e:
                        self.log(f"校對頁產生失敗：{e}")

                self.log("\n完成！已產生以下檔案：")
                for f in saved_files:
                    self.log(f)
                self.set_status(f"完成！共產生 {len(saved_files)} 個檔案")

        except Exception as e:
            self.log("發生錯誤：" + str(e))
            self.log(traceback.format_exc())
            self.set_status("發生錯誤")
            self.set_progress_indeterminate(False)
        finally:
            self.finish_ui()


def main():
    if ctk is None:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "缺少套件",
            "找不到 customtkinter 套件，無法顯示介面。\n\n"
            "請先執行「安裝」腳本，或在終端機輸入：\n"
            "python3 -m pip install customtkinter",
        )
        root.destroy()
        return
    ctk.set_appearance_mode("system")
    ctk.set_default_color_theme("blue")
    root = ctk.CTk()
    set_window_icon(root)
    TranscribeApp(root)
    root.mainloop()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
