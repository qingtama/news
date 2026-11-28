# 音乐周报（Music Weekly）

每周自动从 Billboard、Rolling Stone、Pitchfork 等公开 RSS 源抓取音乐资讯，经 AI 整理成一篇分类的中文图文周报。纯本地运行，跨平台（macOS / Linux / Windows），API Key 只从系统环境变量读取。

## 流程

```
RSS 抓取 → 时间过滤/关键词打分/去重 → DeepSeek 分类+中文摘要 → 下载配图 + AI 生成封面 → Markdown 输出
```

输出在 `output/YYYY-MM-DD/index.md`，配图在同目录 `images/`。

## 首次安装

需要 Python 3.9+。

```bash
cd news
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 环境变量

| 变量 | 必需 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | 是 | https://platform.deepseek.com |
| `ZHIPU_API_KEY` | 否 | https://open.bigmodel.cn，不设则跳过封面生成 |

设置方式（以 macOS / Linux 为例）：

```bash
export DEEPSEEK_API_KEY=sk-xxx
export ZHIPU_API_KEY=xxx
```

Windows PowerShell：`$env:DEEPSEEK_API_KEY = "sk-xxx"`

## 运行

```bash
python run.py              # 完整流程
python run.py --dry-run    # 只抓取+初筛，不调 LLM，用于调试
pytest -q                  # 单元测试
```

## 定时（可选）

**macOS（launchd）**

```bash
export DEEPSEEK_API_KEY=sk-xxx
export ZHIPU_API_KEY=xxx
./scripts/macos_install.sh           # 安装，每周一 09:00 自动运行
./scripts/macos_install.sh status    # 查看状态
./scripts/macos_install.sh uninstall # 卸载
```

日志在 `logs/`。电脑睡眠时唤醒后会补跑；关机则不会跑。

**Linux（cron）**

```bash
crontab -e
# 每周一 09:00，路径和 Key 换成你自己的
0 9 * * 1 cd /path/to/news && DEEPSEEK_API_KEY=sk-xxx ZHIPU_API_KEY=xxx .venv/bin/python run.py >> logs/cron.log 2>&1
```

**Windows（任务计划程序）**

创建基本任务 → 每周一 09:00 → 启动程序：
- 程序：`D:\path\to\news\.venv\Scripts\python.exe`
- 参数：`run.py`
- 起始于：`D:\path\to\news`
- 在"环境变量"或系统环境变量中设好 `DEEPSEEK_API_KEY` / `ZHIPU_API_KEY`

## 配置

`config.yaml` 可调整 RSS 源（`feeds`）、关键词权重（`keywords`）、排除词（`exclude_keywords`）、条数（`top_n`）和时间窗口（`days`）。

## 声明

内容版权归原作者及各媒体所有，周报中每条均附原文链接。仅供个人阅读使用。
