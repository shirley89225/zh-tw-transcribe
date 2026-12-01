# -*- coding: utf-8 -*-
"""
說話者分離（Speaker Diarization）
- 使用 sherpa-onnx：pyannote segmentation-3.0（切出誰在什麼時候講話）
  + 3D-Speaker CAM++ 中文聲紋模型（判斷是不是同一個人）
- 純 CPU、可離線，不需要 Hugging Face token
- 模型第一次使用時從 sherpa-onnx 的 GitHub Releases 下載（約 35MB），
  之後放在 models/diarization/ 資料夾，離線也能用
"""

import os
import shutil
import tarfile
import tempfile
import urllib.request

try:
    import sherpa_onnx
except ImportError:
    sherpa_onnx = None


DIARIZATION_DIR_NAME = "diarization"
SEGMENTATION_FILE = "segmentation.onnx"
EMBEDDING_FILE = "embedding.onnx"

_RELEASES = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
SEGMENTATION_URL = f"{_RELEASES}/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"
SEGMENTATION_MEMBER = "sherpa-onnx-pyannote-segmentation-3-0/model.onnx"
EMBEDDING_URL = f"{_RELEASES}/speaker-recongition-models/3dspeaker_speech_campplus_sv_zh-cn_16k-common.onnx"

# 自動偵測人數時的分群門檻：數字越小越容易把聲音分成不同人，越大越容易合併成同一人
AUTO_THRESHOLD = 0.5
SAMPLE_RATE = 16000


def is_available():
    return sherpa_onnx is not None


def model_paths(models_root):
    d = os.path.join(models_root, DIARIZATION_DIR_NAME)
    return os.path.join(d, SEGMENTATION_FILE), os.path.join(d, EMBEDDING_FILE)


def models_ready(models_root):
    return all(os.path.isfile(p) and os.path.getsize(p) > 0 for p in model_paths(models_root))


def _urlopen(url):
    req = urllib.request.Request(url, headers={"User-Agent": "transcribe-tool"})
    try:
        import ssl
        import certifi  # python.org 版的 Mac Python 沒有內建憑證，有 certifi 就用它
        ctx = ssl.create_default_context(cafile=certifi.where())
        return urllib.request.urlopen(req, timeout=60, context=ctx)
    except ImportError:
        return urllib.request.urlopen(req, timeout=60)


def _download(url, dest, log=None):
    tmp = dest + ".part"
    with _urlopen(url) as resp, open(tmp, "wb") as f:
        shutil.copyfileobj(resp, f, length=1024 * 256)
    os.replace(tmp, dest)


def download_models(models_root, log=None):
    """下載說話者分離模型到 models/diarization/。已存在的檔案會略過。"""
    seg_path, emb_path = model_paths(models_root)
    os.makedirs(os.path.dirname(seg_path), exist_ok=True)

    if not os.path.isfile(seg_path):
        if log:
            log("下載說話者切分模型（約 7MB）...")
        with tempfile.TemporaryDirectory() as td:
            archive = os.path.join(td, "seg.tar.bz2")
            _download(SEGMENTATION_URL, archive)
            with tarfile.open(archive, "r:bz2") as tar:
                src = tar.extractfile(SEGMENTATION_MEMBER)  # 只取出需要的那一個檔案
                if src is None:
                    raise RuntimeError("壓縮檔裡找不到切分模型")
                with open(seg_path + ".part", "wb") as f:
                    shutil.copyfileobj(src, f)
            os.replace(seg_path + ".part", seg_path)

    if not os.path.isfile(emb_path):
        if log:
            log("下載聲紋辨識模型（約 28MB）...")
        _download(EMBEDDING_URL, emb_path)


def run_diarization(audio, models_root, num_speakers=None, progress=None, num_threads=None):
    """對 16kHz 單聲道 float32 音訊做說話者分離。
    num_speakers=None 代表自動偵測人數。
    progress(fraction) 會回報 0~1 的進度。
    回傳 [(start秒, end秒, speaker編號), ...]，依開始時間排序。"""
    if sherpa_onnx is None:
        raise RuntimeError("找不到 sherpa-onnx 套件，請重新執行「安裝」腳本")
    seg_path, emb_path = model_paths(models_root)
    threads = num_threads or max(1, min(4, os.cpu_count() or 1))

    config = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(model=seg_path),
            num_threads=threads,
        ),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=emb_path, num_threads=threads),
        clustering=sherpa_onnx.FastClusteringConfig(
            num_clusters=int(num_speakers) if num_speakers else -1,
            threshold=AUTO_THRESHOLD,
        ),
        min_duration_on=0.3,
        min_duration_off=0.5,
    )
    if not config.validate():
        raise RuntimeError("說話者分離模型設定錯誤，請刪除 models/diarization 資料夾後重試")

    sd = sherpa_onnx.OfflineSpeakerDiarization(config)

    def cb(done, total):
        if progress and total:
            progress(done / total)
        return 0

    result = sd.process(audio, callback=cb).sort_by_start_time()
    turns = [(float(r.start), float(r.end), int(r.speaker)) for r in result]
    turns.sort(key=lambda t: (t[0], t[1]))
    return turns


# ---------------- 把說話者時間軸套到 Whisper 的文字上 ----------------

def _overlaps(start, end, turns):
    """回傳 {speaker: 與 [start, end] 重疊的秒數}"""
    acc = {}
    for s, e, spk in turns:
        if s >= end:
            break
        ov = min(end, e) - max(start, s)
        if ov > 0:
            acc[spk] = acc.get(spk, 0.0) + ov
    return acc


def _nearest_speaker(start, end, turns):
    mid = (start + end) / 2
    best, best_d = None, None
    for s, e, spk in turns:
        d = 0.0 if s <= mid <= e else min(abs(mid - s), abs(mid - e))
        if best_d is None or d < best_d:
            best, best_d = spk, d
    return best


def _pick_speaker(start, end, turns, context=None):
    """決定 [start, end] 這段文字是誰講的。
    1. 先看誰的講話時間跟它重疊最多
    2. 如果有好幾個人差不多（兩人同時出聲），看誰在整句話（context）裡講最久：
       Whisper 通常只會寫下比較大聲、一直在講的那個人，背景的笑聲或「嗯」不會變成文字
    3. 還是平手，才選講話段比較短的那位（短句插話，例如「天啊」）"""
    if end <= start:
        end = start + 0.01
    ov = _overlaps(start, end, turns)
    if not ov:
        return _nearest_speaker(start, end, turns)
    top = max(ov.values())
    cands = [spk for spk, v in ov.items() if v >= top * 0.8]
    if len(cands) == 1:
        return cands[0]

    if context:
        ctx = _overlaps(context[0], context[1], turns)
        ctx_top = max(ctx.get(spk, 0.0) for spk in cands)
        cands = [spk for spk in cands if ctx.get(spk, 0.0) >= ctx_top * 0.8]
        if len(cands) == 1:
            return cands[0]

    shortest = {}
    for s, e, spk in turns:
        if spk in cands and min(end, e) - max(start, s) > 0:
            shortest[spk] = min(shortest.get(spk, 1e9), e - s)
    return min(cands, key=lambda spk: shortest.get(spk, 1e9))


def _join(parts):
    """把 Whisper 的詞串回句子：中文直接相接，英文單字之間保留空白"""
    text = "".join(parts).strip()
    return " ".join(text.split())


def assign_speakers(segments, turns, min_split_chars=2):
    """segments：[{start, end, text, words:[(start, end, word), ...]}]
    回傳新的段落清單，每段多一個 speaker 欄位（從 1 開始、依出場順序編號）。
    有逐字時間的話，會在同一句中換人講話的地方切開。"""
    if not turns:
        return [dict(seg, speaker=1) for seg in segments]

    out = []
    for seg in segments:
        words = seg.get("words") or []
        if not words:
            spk = _pick_speaker(seg["start"], seg["end"], turns)
            out.append({"start": seg["start"], "end": seg["end"], "text": seg["text"], "speaker": spk})
            continue

        # 每個詞各自判斷是誰講的，再把連續同一人的詞合併成一段
        runs = []
        for ws, we, w in words:
            spk = _pick_speaker(ws, we, turns, context=(seg["start"], seg["end"]))
            if runs and runs[-1]["speaker"] == spk:
                runs[-1]["end"] = we
                runs[-1]["parts"].append(w)
            else:
                runs.append({"start": ws, "end": we, "speaker": spk, "parts": [w]})

        # 太短的片段（例如只有一個字）通常是誤判，併回前後段
        changed = True
        while changed and len(runs) > 1:
            changed = False
            for i, r in enumerate(runs):
                if len(_join(r["parts"])) < min_split_chars:
                    j = i - 1 if i > 0 else i + 1
                    a, b = sorted((i, j))
                    merged = {
                        "start": runs[a]["start"], "end": runs[b]["end"],
                        "speaker": runs[j]["speaker"], "parts": runs[a]["parts"] + runs[b]["parts"],
                    }
                    runs[a:b + 1] = [merged]
                    changed = True
                    break
        # 合併後相鄰可能變成同一人，再串一次
        merged_runs = []
        for r in runs:
            if merged_runs and merged_runs[-1]["speaker"] == r["speaker"]:
                merged_runs[-1]["end"] = r["end"]
                merged_runs[-1]["parts"] += r["parts"]
            else:
                merged_runs.append(r)

        for r in merged_runs:
            text = _join(r["parts"])
            if text:
                out.append({"start": r["start"], "end": r["end"], "text": text, "speaker": r["speaker"]})

    # 依出場順序重新編號成 1, 2, 3...（沒有分到任何文字的講者不會出現）
    mapping = {}
    for seg in out:
        if seg["speaker"] not in mapping:
            mapping[seg["speaker"]] = len(mapping) + 1
        seg["speaker"] = mapping[seg["speaker"]]
    return out


def speaker_label(n):
    return f"講者 {n}"
