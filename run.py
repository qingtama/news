"""跨平台入口：补好 PYTHONPATH 后调用主流程，供命令行 / 定时任务使用。

用法：
    python run.py              # 完整流程
    python run.py --dry-run    # 只抓取+初筛

Windows / Linux / macOS 通用。定时任务请指向这个文件。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from music_weekly.main import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
