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

import numpy as np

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

# 第一輪分群的門檻：刻意分得很細（同一人可能被拆成好幾群），第二輪再合併
FINE_THRESHOLD = 0.5
# 第二輪合併：只用夠長的講話段比對聲紋，「嗯」「對」和笑聲太短，聲紋不可靠
RELIABLE_SECONDS = 1.5
WEIGHT_CAP_SECONDS = 60.0     # 講很久的人不會因此佔掉所有名額，講比較少的人也能保留
EMBED_TURNS = 10              # 每一群最多取幾段來算聲紋
EMBED_MAX_SECONDS = 10.0      # 每段最多取幾秒
# 自動偵測人數時：聲紋差距小於這個值就當成同一人；講話總長太短的不算一位講者
AUTO_MERGE_DISTANCE = 0.4
AUTO_MIN_SECONDS = 8.0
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


def _unit(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else v


def merge_groups(vectors, seconds, num_speakers=None):
    """把同一人的群合併。vectors 是每群的聲紋（長度 1），seconds 是每群的講話秒數。
    有指定人數就合併到剩那麼多人，否則合併到彼此都不像為止。
    回傳 [[群的索引, ...], ...]，每個元素是一個人。"""
    groups = [[i] for i in range(len(vectors))]
    vecs = [np.asarray(v, dtype=np.float64) for v in vectors]
    secs = [float(x) for x in seconds]
    while len(groups) > max(1, num_speakers or 1):
        best = None
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                dist = 1.0 - float(vecs[i] @ vecs[j])
                if num_speakers:
                    # 講很少的群優先併掉，避免一小段雜音佔掉一個人的名額
                    wi, wj = min(secs[i], WEIGHT_CAP_SECONDS), min(secs[j], WEIGHT_CAP_SECONDS)
                    dist *= wi * wj / (wi + wj)
                if best is None or dist < best[0]:
                    best = (dist, i, j)
        dist, i, j = best
        if not num_speakers and dist > AUTO_MERGE_DISTANCE:
            break
        vecs[i] = _unit(vecs[i] * secs[i] + vecs[j] * secs[j])
        secs[i] += secs[j]
        groups[i] += groups[j]
        del groups[j], vecs[j], secs[j]

    if not num_speakers:
        kept = [g for g, sec in zip(groups, secs) if sec >= AUTO_MIN_SECONDS]
        groups = kept or [groups[secs.index(max(secs))]]
    return groups


def regroup_turns(turns, embed, num_speakers=None):
    """第二輪分群：把分得太細的 turns 重新歸到正確的人。
    embed(start, end) 回傳那段聲音的聲紋（長度 1），算不出來時回傳 None。
    可用的聲音不夠分成指定人數時回傳 None。"""
    by_group = {}
    for t in turns:
        if t[1] - t[0] >= RELIABLE_SECONDS:
            by_group.setdefault(t[2], []).append(t)

    ids, vectors, seconds = [], [], []
    for gid, group in by_group.items():
        total = 0.0
        for s, e, _ in sorted(group, key=lambda t: t[0] - t[1])[:EMBED_TURNS]:
            length = min(e - s, EMBED_MAX_SECONDS)
            v = embed(s, s + length)
            if v is not None:
                total = total + v * length
        if isinstance(total, float):
            continue
        ids.append(gid)
        vectors.append(_unit(total))
        seconds.append(sum(e - s for s, e, _ in group))
    if not ids or len(ids) < (num_speakers or 1):
        return None

    people = merge_groups(vectors, seconds, num_speakers)
    voices = [_unit(sum(vectors[i] * seconds[i] for i in g)) for g in people]
    person_of = {ids[i]: n for n, g in enumerate(people) for i in g}

    def closest(v, exclude=()):
        options = [n for n in range(len(voices)) if n not in exclude]
        return max(options or range(len(voices)), key=lambda n: float(voices[n] @ v))

    for i, gid in enumerate(ids):  # 自動偵測時被排除的零星片段，歸給聲音最像的人
        person_of.setdefault(gid, closest(vectors[i]))

    long_turns = [(s, e, person_of[g]) for s, e, g in turns if e - s >= RELIABLE_SECONDS and g in person_of]
    out = list(long_turns)
    for s, e, g in turns:
        if e - s >= RELIABLE_SECONDS and g in person_of:
            continue
        # 短句：如果是在別人講話時插進來的，就不會是正在講話的那個人
        talking = {n for ls, le, n in long_turns if min(e, le) - max(s, ls) > (e - s) * 0.5}
        v = embed(s, e)
        if v is not None:
            out.append((s, e, closest(v, talking)))
    out.sort(key=lambda t: (t[0], t[1]))
    return out


def _diarize(audio, seg_path, emb_path, threads, num_clusters, progress):
    config = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(model=seg_path),
            num_threads=threads,
        ),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=emb_path, num_threads=threads),
        clustering=sherpa_onnx.FastClusteringConfig(num_clusters=num_clusters, threshold=FINE_THRESHOLD),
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


def _make_embedder(audio, emb_path, threads):
    extractor = sherpa_onnx.SpeakerEmbeddingExtractor(
        sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=emb_path, num_threads=threads)
    )

    def embed(start, end):
        samples = audio[int(start * SAMPLE_RATE):int(end * SAMPLE_RATE)]
        if len(samples) == 0:
            return None
        stream = extractor.create_stream()
        stream.accept_waveform(SAMPLE_RATE, samples)
        stream.input_finished()
        if not extractor.is_ready(stream):
            return None
        return _unit(np.asarray(extractor.compute(stream), dtype=np.float64))

    return embed


def run_diarization(audio, models_root, num_speakers=None, progress=None, num_threads=None):
    """對 16kHz 單聲道 float32 音訊做說話者分離。
    num_speakers=None 代表自動偵測人數。
    progress(fraction) 會回報 0~1 的進度。
    回傳 [(start秒, end秒, speaker編號), ...]，依開始時間排序。

    sherpa-onnx 直接指定人數時，常把「嗯」「對」和笑聲當成一個人，再把真正的講者全併成另一人。
    所以先讓它分得很細，再由 regroup_turns 用夠長的講話段合併成正確的人數。"""
    if sherpa_onnx is None:
        raise RuntimeError("找不到 sherpa-onnx 套件，請重新執行「安裝」腳本")
    seg_path, emb_path = model_paths(models_root)
    threads = num_threads or max(1, min(4, os.cpu_count() or 1))

    turns = _diarize(audio, seg_path, emb_path, threads, -1, progress)
    if not turns:
        return turns
    regrouped = regroup_turns(turns, _make_embedder(audio, emb_path, threads), num_speakers)
    if regrouped is not None:
        return regrouped
    if num_speakers:  # 錄音太短、可比對的聲音不夠，退回直接指定人數的做法
        return _diarize(audio, seg_path, emb_path, threads, int(num_speakers), progress)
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
