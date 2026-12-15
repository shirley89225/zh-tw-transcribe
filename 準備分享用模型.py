# -*- coding: utf-8 -*-
"""
下載模型檔案，準備打包成「離線分享版」

執行後會在這個資料夾裡建立 models/<模型大小> 資料夾，
之後把這個 models 資料夾，跟打包好的 App 放在「同一層」，
一起壓縮分享出去，對方就完全不需要網路下載模型了。
"""
import os

# (資料夾名稱, Hugging Face 上的模型, 備註)
# 資料夾名稱必須跟 transcribe_app.py 裡的模型代號一致，程式才找得到
MODEL_CHOICES = [
    ("tiny", "Systran/faster-whisper-tiny", ""),
    ("base", "Systran/faster-whisper-base", ""),
    ("small", "Systran/faster-whisper-small", ""),
    ("medium", "Systran/faster-whisper-medium", ""),
    ("large-v3", "Systran/faster-whisper-large-v3", ""),
    ("breeze-taigi", "weemed/Breeze-ASR-26-ct2", "台語，Apache 2.0，第三方轉檔版"),
    ("diarization", None, "區分說話者用（約 35MB，從 sherpa-onnx GitHub 下載）"),
]


def main():
    print("=" * 50)
    print("  準備離線分享用的模型檔案")
    print("=" * 50)
    print("可選擇的模型（模型越大，檔案也越大）：")
    for i, (name, _repo, note) in enumerate(MODEL_CHOICES, start=1):
        print(f"  {i}. {name}" + (f"  - {note}" if note else ""))
    print()
    choice = input("請輸入要下載的模型編號，多個用逗號分隔（例如 3 或 3,4）：").strip()

    indices = [x.strip() for x in choice.split(",") if x.strip()]
    if not indices:
        print("沒有輸入任何選項，結束。")
        return

    base_dir = os.path.dirname(os.path.abspath(__file__))
    models_dir = os.path.join(base_dir, "models")

    downloaded = []
    for idx in indices:
        try:
            size, repo_id, note = MODEL_CHOICES[int(idx) - 1]
        except (ValueError, IndexError):
            print(f"忽略無效的選項：{idx}")
            continue

        target_dir = os.path.join(models_dir, size)
        print(f"\n開始下載「{size}」模型到：{target_dir}")
        print("這可能需要幾分鐘到數十分鐘，依模型大小與網速而定，請耐心等候...")
        try:
            if repo_id is None:
                import speaker_diarization
                speaker_diarization.download_models(models_dir, log=print)
            else:
                try:
                    from huggingface_hub import snapshot_download
                except ImportError:
                    print("找不到 huggingface_hub 套件，請先執行「安裝」腳本完成環境設定。")
                    continue
                snapshot_download(repo_id=repo_id, local_dir=target_dir)
            print(f"「{size}」模型下載完成！")
            downloaded.append(size)
        except Exception as e:
            print(f"下載「{size}」模型時發生錯誤：{e}")

    print("\n" + "=" * 50)
    if downloaded:
        print(f"完成！已下載模型：{', '.join(downloaded)}")
        print(f"models 資料夾位置：{models_dir}")
        print()
        print("接下來的步驟：")
        print("1. 打包成執行檔（雙擊「打包成執行檔」腳本）")
        print("2. 把這個 models 資料夾，複製到跟執行檔同一層的位置：")
        print("   Windows：放進 dist\\逐字稿轉譯工具 資料夾裡，跟 .exe 並排")
        print("   Mac：放進 dist 資料夾裡，跟 .app 並排")
        print("3. 壓縮、分享出去：")
        print("   Windows：壓縮「逐字稿轉譯工具」整個資料夾，不能只拿 .exe")
        print("   Mac：把 .app 跟 models 資料夾一起壓縮")
        print("   對方使用這些已下載的模型大小時，就完全不需要網路了")
    else:
        print("沒有成功下載任何模型。")
    print("=" * 50)
    input("按 Enter 鍵結束...")


if __name__ == "__main__":
    main()
