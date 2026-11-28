# 音乐周报（Music Weekly）

每周自动从 Billboard、Rolling Stone、Pitchfork 等公开 RSS 源抓取音乐资讯，经 AI 整理成一篇分类的中文图文周报。纯本地运行，API Key 只存在本机 `.env` 中。

## 流程

```
RSS 抓取 → 时间过滤/关键词打分/去重 → DeepSeek 分类+中文摘要 → 下载配图 + AI 生成封面 → Markdown 输出
```

输出在 `output/YYYY-MM-DD/index.md`，配图在同目录 `images/`。

## 首次安装

```bash
cd /Users/haoxiuqing/Code/news
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# 编辑 .env 填入两个 Key：
#   DEEPSEEK_API_KEY  https://platform.deepseek.com
#   ZHIPU_API_KEY     https://open.bigmodel.cn
```

## 运行

```bash
./scripts/schedule.sh run       # 手动跑一次
python -m music_weekly.main --dry-run   # 只抓取+初筛，不调 LLM，用于调试
pytest -q                               # 单元测试
```

需要 `PYTHONPATH=src`，或者直接用上面封装好的脚本。

## 定时（macOS launchd）

```bash
./scripts/schedule.sh install    # 安装，每周一 09:00 自动运行
./scripts/schedule.sh status     # 查看状态
./scripts/schedule.sh uninstall  # 卸载
```

日志在 `logs/music-weekly.log`。电脑在运行时间处于睡眠状态的话，唤醒后会补跑一次；关机状态下则不会跑，开机后可手动 `run` 一次。

## 配置

`config.yaml` 可调整 RSS 源（`feeds`）、关键词权重（`keywords`）、排除词（`exclude_keywords`）、条数（`top_n`）和时间窗口（`days`）。

## 声明

内容版权归原作者及各媒体所有，周报中每条均附原文链接。仅供个人阅读使用。
