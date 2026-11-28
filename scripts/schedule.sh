#!/bin/bash
# 安装/卸载/查看 launchd 定时任务
# 用法: ./scripts/schedule.sh [install|uninstall|status|run]
set -e

LABEL="com.qingtama.music-weekly"
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PLIST_SRC="$PROJECT_DIR/scripts/$LABEL.plist"
PLIST_DST="$HOME/Library/LaunchAgents/$LABEL.plist"

case "${1:-install}" in
  install)
    mkdir -p "$HOME/Library/LaunchAgents" "$PROJECT_DIR/logs"
    cp "$PLIST_SRC" "$PLIST_DST"
    launchctl unload "$PLIST_DST" 2>/dev/null || true
    launchctl load "$PLIST_DST"
    echo "已安装。每周一 09:00 自动运行。日志: $PROJECT_DIR/logs/"
    ;;
  uninstall)
    launchctl unload "$PLIST_DST" 2>/dev/null || true
    rm -f "$PLIST_DST"
    echo "已卸载。"
    ;;
  status)
    launchctl list | grep "$LABEL" || echo "未安装"
    ;;
  run)
    cd "$PROJECT_DIR"
    PYTHONPATH=src "$PROJECT_DIR/.venv/bin/python" -m music_weekly.main
    ;;
  *)
    echo "用法: $0 [install|uninstall|status|run]"
    exit 1
    ;;
esac
