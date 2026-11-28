"""跨平台入口：补好 PYTHONPATH 后调用主流程，供命令行 / 定时任务使用。

用法：
    python run.py              # 完整流程
    python run.py --dry-run    # 只抓取+初筛

Windows / Linux / macOS 通用。定时任务请指向这个文件。

如果依赖安装在项目根目录的 .venv 里而当前解释器没有安装，会自动用 .venv 里的 Python 重新执行。
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _ensure_venv() -> None:
    if os.environ.get("_MUSIC_WEEKLY_REEXEC"):
        return
    try:
        import feedparser  # noqa: F401
        return
    except ImportError:
        pass
    bin_dir = "Scripts" if os.name == "nt" else "bin"
    exe = "python.exe" if os.name == "nt" else "python"
    venv_python = ROOT / ".venv" / bin_dir / exe
    if not venv_python.exists():
        sys.exit(
            f"依赖未安装，且未找到 {venv_python}。\n"
            "请先执行：\n"
            "  python3 -m venv .venv\n"
            "  .venv/bin/pip install -r requirements.txt"
        )
    env = dict(os.environ, _MUSIC_WEEKLY_REEXEC="1")
    sys.exit(subprocess.call([str(venv_python), *sys.argv], env=env))


_ensure_venv()
sys.path.insert(0, str(ROOT / "src"))

from music_weekly.main import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
