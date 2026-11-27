# 音乐周报（Music Weekly）

每周自动从 Billboard、Rolling Stone、Pitchfork 等公开 RSS 源抓取音乐资讯，经 AI 整理成一篇分类的中文图文周报。

## 流程

```
RSS 抓取 → 时间过滤/关键词打分/去重 → DeepSeek 分类+中文摘要 → 下载配图 + AI 生成封面 → Markdown 输出 → git 提交
```

输出在 `output/YYYY-MM-DD/index.md`，配图在同目录 `images/`。

## 本地运行

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export DEEPSEEK_API_KEY=sk-xxx
export ZHIPU_API_KEY=xxx

PYTHONPATH=src python -m music_weekly.main            # 完整流程
PYTHONPATH=src python -m music_weekly.main --dry-run  # 只抓取+初筛，不调 LLM
pytest -q                                            # 单元测试
```

## 定时

`.github/workflows/weekly.yml`：每周一北京时间 09:00 自动运行，产物提交到 `output/`。

需要在仓库 **Settings → Secrets and variables → Actions** 添加：

| Secret | 说明 | 获取地址 |
|---|---|---|
| `DEEPSEEK_API_KEY` | 文本摘要/分类 | https://platform.deepseek.com |
| `ZHIPU_API_KEY` | AI 生成封面图 | https://open.bigmodel.cn |

也可以在 Actions 页面手动触发（workflow_dispatch）。

## 配置

`config.yaml` 可调整 RSS 源（`feeds`）、关键词权重（`keywords`）、排除词（`exclude_keywords`）、条数（`top_n`）和时间窗口（`days`）。

## 声明

内容版权归原作者及各媒体所有，周报中每条均附原文链接。仅供个人阅读使用。
