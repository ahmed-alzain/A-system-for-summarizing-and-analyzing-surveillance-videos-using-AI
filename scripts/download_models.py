from __future__ import annotations

import sys
import os
from pathlib import Path

# Add repo root to sys.path
REPO_ROOT = Path(__file__).resolve().parents[1]
PRETRAINED_DIR = REPO_ROOT / "pretrained"
PRETRAINED_DIR.mkdir(parents=True, exist_ok=True)

QWEN_MODEL_DIR = PRETRAINED_DIR / "qwen"


def download_qwen_model(model_repo_id: str = "Qwen/Qwen3-VL-Embedding-8B") -> None:
    """Download Qwen model weights into the project's pretrained/qwen folder."""
    print(f"==================================================")
    print(f"🚀 بدء تحميل نموذج Qwen إلى مجلد المشروع:")
    print(f"   المسار المستهدف: {QWEN_MODEL_DIR}")
    print(f"   معرف النموذج: {model_repo_id}")
    print(f"==================================================")

    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        print("⚠️ مكتبة huggingface_hub غير مثبتة. تيار التثبيت...")
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "huggingface_hub"])
        from huggingface_hub import snapshot_download

    QWEN_MODEL_DIR.mkdir(parents=True, exist_ok=True)

    try:
        snapshot_download(
            repo_id=model_repo_id,
            local_dir=str(QWEN_MODEL_DIR),
            local_dir_use_symlinks=False,
            resume_download=True,
        )
        print(f"✅ تم تحميل نموذج Qwen بنجاح إلى: {QWEN_MODEL_DIR}")
    except Exception as exc:
        print(f"⚠️ يتعذر تنزيل {model_repo_id}، جاري تجربة النموذج الخفيف Qwen2B...")
        try:
            snapshot_download(
                repo_id="Qwen/Qwen3-VL-Embedding-2B",
                local_dir=str(QWEN_MODEL_DIR),
                local_dir_use_symlinks=False,
                resume_download=True,
            )
            print(f"✅ تم تحميل نموذج Qwen2B بنجاح إلى: {QWEN_MODEL_DIR}")
        except Exception as err:
            print(f"❌ فشل تنزيل النموذج: {err}")
            sys.exit(1)


if __name__ == "__main__":
    download_qwen_model()
