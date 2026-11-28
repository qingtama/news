#!/bin/bash
# macOS 专用：从模板生成 launchd 配置并安装。
# Key 从当前 shell 环境变量读取（launchd 不读 .zshrc，所以必须在这里注入）。
#
# 用法：
#   export DEEPSEEK_API_KEY=sk-xxx
#   export ZHIPU_API_KEY=xxx
#   ./scripts/macos_install.sh            # 安装
#   ./scripts/macos_install.sh uninstall  # 卸载
#   ./scripts/macos_install.sh status     # 查看状态
set -e

LABEL="com.qingtama.music-weekly"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TEMPLATE="$ROOT/scripts/macos-launchd.plist.template"
PLIST="$ROOT/scripts/$LABEL.plist"
DST="$HOME/Library/LaunchAgents/$LABEL.plist"
PYTHON="$ROOT/.venv/bin/python"

case "${1:-install}" in
  install)
    if [ -z "$DEEPSEEK_API_KEY" ]; then
      echo "错误：请先 export DEEPSEEK_API_KEY" >&2; exit 1
    fi
    [ -x "$PYTHON" ] || { echo "错误：未找到 $PYTHON，请先创建 venv 并安装依赖" >&2; exit 1; }

    mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/logs"
    # 用 python 做转义替换，避免 sed 处理特殊字符出问题
    "$PYTHON" - "$TEMPLATE" "$PLIST" "$ROOT" "$PYTHON" "$DEEPSEEK_API_KEY" "${ZHIPU_API_KEY:-}" <<'PY'
import sys
from xml.sax.saxutils import escape
tpl, out, root, python, deepseek, zhipu = sys.argv[1:7]
s = open(tpl, encoding="utf-8").read()
for k, v in {
    "__ROOT__": root, "__PYTHON__": python,
    "__DEEPSEEK_API_KEY__": deepseek, "__ZHIPU_API_KEY__": zhipu,
}.items():
    s = s.replace(k, escape(v))
open(out, "w", encoding="utf-8").write(s)
PY
    chmod 600 "$PLIST"
    cp "$PLIST" "$DST"
    chmod 600 "$DST"
    launchctl unload "$DST" 2>/dev/null || true
    launchctl load "$DST"
    echo "已安装：每周一 09:00 自动运行。日志：$ROOT/logs/"
    ;;
  uninstall)
    launchctl unload "$DST" 2>/dev/null || true
    rm -f "$DST" "$PLIST"
    echo "已卸载。"
    ;;
  status)
    launchctl list | grep "$LABEL" || echo "未安装"
    ;;
  *)
    echo "用法：$0 [install|uninstall|status]"; exit 1
    ;;
esac
