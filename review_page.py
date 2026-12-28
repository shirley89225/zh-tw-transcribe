# -*- coding: utf-8 -*-
"""
校對頁（HTML）
- 把逐字稿做成一個網頁檔，用瀏覽器打開後，點任何一句就會從那裡播放原始音檔
- 不需要網路，也不需要開著本工具；只要網頁跟音檔放在同一個資料夾即可
"""

import html
import os
from urllib.parse import quote

# 各家瀏覽器都能直接播放、而且能準確跳到指定秒數的格式；其他格式會另外轉一份 .m4a
BROWSER_PLAYABLE = {".mp3", ".wav", ".m4a", ".mp4", ".flac"}
CONVERTED_SUFFIX = "_校對用音檔.m4a"


def needs_conversion(media_path):
    return os.path.splitext(media_path)[1].lower() not in BROWSER_PLAYABLE


def convert_to_m4a(media_path, out_path):
    """把瀏覽器不能播的格式（mkv、avi、wma…）抽出聲音存成 .m4a"""
    import av

    tmp = out_path + ".part"
    try:
        with av.open(media_path) as src, av.open(tmp, "w", format="ipod") as dst:
            stream = dst.add_stream("aac", rate=44100, layout="mono")
            stream.bit_rate = 96000
            resampler = av.AudioResampler(format="fltp", layout="mono", rate=44100)
            samples = 0

            def write(frames):
                nonlocal samples
                for frame in frames:
                    # 時間從 0 開始連續計算，才會跟語音辨識的秒數一致
                    frame.pts = samples
                    samples += frame.samples
                    dst.mux(stream.encode(frame))

            for frame in src.decode(audio=0):
                frame.pts = None
                write(resampler.resample(frame))
            write(resampler.resample(None))
            dst.mux(stream.encode(None))
        os.replace(tmp, out_path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def save_review_html(path, title, paragraphs, audio_path, format_time, separator):
    """paragraphs：[{start, speaker_label 或 None, segments:[{start, end, text}], missing}]
    audio_path 必須跟 path 在同一個資料夾（網頁用相對路徑找音檔）。"""
    blocks = []
    for para in paragraphs:
        speaker = para["speaker_label"]
        label = f'<b class="spk">{html.escape(speaker)}：</b>' if speaker else ""
        spans = ""
        prev_text = ""
        for seg in para["segments"]:
            spans += (
                f'{separator(prev_text, seg["text"])}<span class="s" data-s="{seg["start"]:.2f}" title="{format_time(seg["start"])}">'
                f'{html.escape(seg["text"])}</span>'
            )
            prev_text = seg["text"]
        blocks.append(
            f'<section{" class=miss" if para["missing"] else ""}><button class="t" data-s="{para["start"]:.2f}" title="從這一段開始播放">'
            f'▶ {format_time(para["start"])}</button><p>{label}{spans}</p></section>'
        )
    audio_name = os.path.basename(audio_path)
    page = _TEMPLATE
    # 逐字稿內容最後才代入，避免內文剛好出現佔位符號
    for key, value in (
        ("@@TITLE@@", html.escape(title)),
        ("@@AUDIO_SRC@@", html.escape(quote(audio_name))),
        ("@@AUDIO_NAME@@", html.escape(audio_name)),
        ("@@BODY@@", "\n".join(blocks)),
    ):
        page = page.replace(key, value)
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)


_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-Hant-TW">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>@@TITLE@@｜校對頁</title>
<style>
:root { color-scheme: light dark; --bg:#fff; --fg:#1f2937; --muted:#667085; --line:#e5e7eb;
        --bar:#f8fafc; --accent:#1d64c8; --hover:#eaf1fc; --now:#ffe9a8; --warn:#b42318; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#16181d; --fg:#e6e8ec; --muted:#9aa3b2; --line:#2c313a;
          --bar:#1e2128; --accent:#7fb0f5; --hover:#26344a; --now:#5c4a12; --warn:#ff9b8f; }
}
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--fg); line-height:1.9; font-size:17px;
       font-family:-apple-system,"PingFang TC","Microsoft JhengHei",sans-serif; }
main { max-width:860px; margin:0 auto; padding:32px 20px 180px; }
h1 { font-size:24px; line-height:1.4; margin:0 0 4px; overflow-wrap:anywhere; }
.hint { color:var(--muted); font-size:14px; margin:0 0 28px; }
section { display:grid; grid-template-columns:104px 1fr; gap:14px; margin-bottom:20px; }
section p { margin:0; overflow-wrap:anywhere; }
.t { align-self:start; margin-top:3px; padding:3px 6px; font:inherit; font-size:13px; line-height:1.5;
     color:var(--accent); background:none; border:1px solid var(--line); border-radius:6px;
     cursor:pointer; font-variant-numeric:tabular-nums; user-select:none; -webkit-user-select:none; }
.t:hover, .s:hover { background:var(--hover); }
.s { cursor:pointer; border-radius:3px; }
.s.now { background:var(--now); }
.miss p { color:var(--warn); }
#bar { position:fixed; inset:auto 0 0 0; background:var(--bar); border-top:1px solid var(--line); }
#bar > div { max-width:860px; margin:0 auto; padding:10px 20px; display:flex; flex-wrap:wrap;
             gap:8px 12px; align-items:center; font-size:14px; }
audio { flex:1 1 300px; min-width:0; height:40px; }
#bar button, #bar select { font:inherit; padding:4px 8px; }
#err { flex-basis:100%; color:#c0362c; }
[hidden] { display:none !important; }
@media (max-width:600px) { section { grid-template-columns:1fr; gap:4px; } .t { justify-self:start; } }
@media print { #bar, .hint { display:none; } main { padding:0; } }
</style>
</head>
<body>
<main>
<h1>@@TITLE@@</h1>
<p class="hint">點文字：從那一句播放　｜　空白鍵：播放／暫停　｜　← →：倒退／快轉 3 秒</p>
@@BODY@@
</main>
<div id="bar"><div>
<audio id="a" controls preload="metadata" src="@@AUDIO_SRC@@"></audio>
<button id="back" type="button">倒退 3 秒</button>
<label>速度 <select id="rate">
<option>0.5</option><option>0.75</option><option selected>1</option><option>1.25</option><option>1.5</option><option>2</option>
</select></label>
<label><input id="follow" type="checkbox" checked> 跟著捲動</label>
<div id="err" hidden>無法播放音檔「@@AUDIO_NAME@@」。請把它跟這個網頁放在同一個資料夾，或手動選擇：
<input id="pick" type="file" accept="audio/*,video/*"></div>
</div></div>
<script>
(function () {
  var a = document.getElementById("a"), err = document.getElementById("err");
  var spans = Array.prototype.slice.call(document.querySelectorAll(".s"));
  var starts = spans.map(function (s) { return +s.dataset.s; });
  var now = null;

  function playFrom(t) {
    a.currentTime = t;
    var p = a.play();
    if (p) p.catch(function () {});  // 載入失敗時由 error 事件顯示提示
  }
  function skip(d) { a.currentTime = Math.max(0, a.currentTime + d); }

  document.querySelector("main").addEventListener("click", function (e) {
    var el = e.target.closest(".t, .s");
    if (!el) return;
    // 正在選取文字（要複製）時不要播放
    if (el.classList.contains("s") && String(window.getSelection())) return;
    el.blur();
    playFrom(+el.dataset.s);
  });

  function update() {
    var lo = 0, hi = starts.length, t = a.currentTime + 0.05;
    while (lo < hi) { var m = (lo + hi) >> 1; if (starts[m] <= t) lo = m + 1; else hi = m; }
    var el = lo ? spans[lo - 1] : null;
    if (el === now) return;
    if (now) now.classList.remove("now");
    now = el;
    if (!el) return;
    el.classList.add("now");
    if (document.getElementById("follow").checked && !a.paused) {
      var r = el.getBoundingClientRect();
      if (r.top < 40 || r.bottom > window.innerHeight - 130) el.scrollIntoView({ block: "center" });
    }
  }
  a.addEventListener("timeupdate", update);
  a.addEventListener("seeked", update);
  a.addEventListener("error", function () { err.hidden = false; });
  a.addEventListener("loadedmetadata", function () {
    err.hidden = true;
    a.playbackRate = +document.getElementById("rate").value;
  });
  if (a.error) err.hidden = false;

  document.getElementById("pick").addEventListener("change", function () {
    if (this.files[0]) a.src = URL.createObjectURL(this.files[0]);
  });
  document.getElementById("back").addEventListener("click", function () { this.blur(); skip(-3); });
  document.getElementById("rate").addEventListener("change", function () {
    a.playbackRate = +this.value; this.blur();
  });
  document.addEventListener("keydown", function (e) {
    if (e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|SELECT|BUTTON|AUDIO)$/.test(e.target.tagName)) return;
    if (e.key === " ") { e.preventDefault(); if (a.paused) playFrom(a.currentTime); else a.pause(); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); skip(-3); }
    else if (e.key === "ArrowRight") { e.preventDefault(); skip(3); }
  });
})();
</script>
</body>
</html>
"""
