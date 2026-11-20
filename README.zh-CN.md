<div align="center">

# Cicada · 蝉语

**读懂专业课，也能用英语把想法说清楚。**

为在英语环境中学习的中文母语学生，做一个能一起读课件、练表达的学习伙伴。

[English](README.md) · **简体中文**

[看看怎么用](#看看怎么用) · [快速开始](#快速开始) · [按需配置](#按需配置) · [项目文档](#项目文档)

</div>

![Cicada 学习工作台：青芽伙伴，以及读课件、练表达、复述概念和讨论项目四个学习入口](docs/screenshots/companions/01-partner-home.png)

<p align="center"><sub>文中均为应用真实截图，使用内置演示模式。当前界面以中文为主，练习内容包含英语。</sub></p>

## 为什么做 Cicada

刚到美国时，我一直有些难以适应这里的语言环境。于是我开始做 Cicada：把自己正在学的材料放进来，选一个喜欢的角色，围绕这些内容练习表达。

从读懂课件，到准备几句能用上的英语，再到和两位 AI 组员预演项目讨论，Cicada 希望把这些步骤连起来。它还在早期开发中，更多语言支持也是我想继续探索的方向。

## 看看怎么用

### 1. 对照原文，把知识读明白

左边看 PDF 原页，右边一次读一张双语知识卡。在核心概念、专业术语和练习问题之间切换；有疑问时，点击引用回到对应页面，也可以围绕当前课程资料提问。

![资料阅读页：PDF 原页与中英知识卡并排，知识卡附有可跳转的来源页码](docs/screenshots/companions/02-compact-reader.png)

### 2. 把理解过的内容，变成自己的说法

为课堂回答、项目启动、进度汇报、方案讨论、沟通澄清和会议收尾准备表达。按语言水平和美式／英式英语偏好生成语料，改成自己的话，收藏下来，或直接带进下一次讨论。

![双语语料库：进度汇报的英语表达、中文解释，以及编辑、收藏和用于会议的操作](docs/screenshots/companions/03-expression-widget.png)

### 3. 开会之前，先练一次

填写项目目标、自己的分工和当前进度，再为两位 AI 组员分别设置职责和讨论方式。结合课程资料练习回应追问，卡住时可以请对方换一种说法，也可以暂停、恢复或回看完整对话。

无需配置语音，也能先用文字练习。录音、转写和角色声音可以按需接入。

![项目讨论页：两位伙伴、当前英语追问、课件引用、讨论议程与发言输入框](docs/screenshots/companions/05-companion-discussion.png)

### 4. 练完之后，知道下一次改哪里

知识理解和语言表达分开反馈，重要纠正可以再练，报告可以导出为 Markdown。只想练一个概念时，也可以选择「说给伙伴听」：4 轮对话，最多 5 分钟。

![学习档案页：保存练习报告，分别查看知识理解、语言表达和项目下一步](docs/screenshots/companions/06-preserved-report.png)

<details>
<summary><strong>选一位喜欢的伙伴，电脑和手机上都能练</strong></summary>

青芽（Sprig）、小青（Pebble）、桃桃（Coral），选你喜欢的就好。伙伴选择和减少动效偏好会保存；外形与项目职责、讨论方式及声线分别设置。

<p align="center">
  <img src="docs/screenshots/companions/08-mobile-home.png" width="260" alt="手机端工作台：伙伴选择与四个学习任务">
  <img src="docs/screenshots/companions/09-mobile-conversation.png" width="260" alt="手机端概念复述：英语追问和回复输入框">
</p>

</details>

## 快速开始

**运行要求：** Python 3.11+（推荐 3.12）、Node.js 20.9+、npm 和 Git。已在 Apple Silicon Mac 和 Ubuntu 24.04 上验证。

**快捷方式：** 装了 `make` 的话，`make setup && make env` 等同于第 1 步（有 [uv](https://docs.astral.sh/uv/) 时自动用 uv），`make dev` 等同于第 3 步。直接运行 `make` 可以看到全部命令。

### 1. 下载项目，安装依赖

```bash
git clone https://github.com/AbugCcca/Cicada.git
cd Cicada

# 已有 .env 时保留原配置。
[ -f .env ] || cp .env.example .env
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
```

<details>
<summary><strong>Ubuntu 24.04 的准备</strong></summary>

- 用 `sudo apt install git make python3-venv` 安装基础工具。
- Node.js 20.9+ 建议用 [nvm](https://github.com/nvm-sh/nvm) 安装，不要用 Ubuntu 自带的旧版 `nodejs`。
- 终端里开着 conda 也没关系：上面的命令只用项目自己的 `backend/.venv`，不需要退出 conda。
- 本地千问：安装 [Linux 版 Ollama](https://ollama.com/download/linux)。它会作为系统服务运行在 `127.0.0.1:11434`，`make qwen` 只需要下载模型。

</details>

### 2. 选择体验方式

**先看看效果，不需要密钥：** 在根目录 `.env` 中设置：

```dotenv
CICADA_STORAGE_BACKEND=local
CICADA_AI_MODE=demo
```

启动后，点击首页的 **「试试可选示例」**，加载一门市场研究示例课程。演示模式使用明确标记的示例内容，不会为你自己上传的资料生成 AI 学习笔记。

**用自己的材料正式练习：** 项目默认使用本地存储和真实 AI，在根目录 `.env` 中填写：

```dotenv
CICADA_STORAGE_BACKEND=local
CICADA_AI_MODE=real
OPENAI_API_KEY=your_api_key
OPENAI_MODEL=your_model_id
```

选择你的账户可用、支持 Responses API 和严格结构化输出的模型，无需配置 Supabase。密钥只放在服务端，不要提交到仓库。真实 AI 和可选语音服务可能产生供应商费用。

### 3. 启动，开始学习

```bash
./scripts/dev.sh
```

打开 **[http://127.0.0.1:3000](http://127.0.0.1:3000)**。启动器会同时运行网页、API 和文档处理进程，按 `Ctrl+C` 一起关闭。

使用真实 AI 时，先在 **「服务配置与测试」** 中测试文字模型，再创建课程、填写作业要求并上传 PDF。PowerPoint 课件请先转成 PDF。新账户从空工作台开始，由你决定学什么。

遇到问题可以查看[配置与排错指南](docs/SETUP.zh-CN.md)。

## 按需配置

| 你想做什么 | 需要什么 |
| --- | --- |
| 不用密钥，体验示例课程 | `CICADA_AI_MODE=demo` |
| 为自己的课程生成笔记、语料并练习讨论 | 本地千问 3 / Ollama，或在服务入口填写 API；见[模型配置](docs/MODELS_WHITEBOARD.md) |
| 录音并转成文字 | 使用 OpenAI 密钥，另填 `OPENAI_STT_MODEL` |
| 听到角色声音 | ElevenLabs 配置，以及 `voices.json` 中经过人工试听确认的声线 |
| 识别扫描页 | 安装可选 Docling 依赖，设置 `DOCUMENT_PARSER=docling` |
| 使用云端账户和存储 | 配置可选 Supabase，设置 `CICADA_STORAGE_BACKEND=supabase` |

课程记录和文件默认保存在本机的 `data/cicada.sqlite3` 与 `data/files/`。**本地存储与模型位置分别选择：** 本地 Ollama 在后端电脑推理；云端 API 会收到相关课程文本和练习内容；可选语音服务会接收完成任务所需的音频或文本。

完整变量见 [`.env.example`](.env.example)，语音、OCR、云端存储和数据处理说明见[配置指南](docs/SETUP.zh-CN.md)。

## 本地开发

前端使用 **Next.js、React、TypeScript 和 Tailwind CSS**；**FastAPI** 处理请求，独立 **Python Worker** 解析文档。默认使用 **SQLite 和本地文件**，也提供 Supabase 适配。

```text
frontend/       网页界面与 API 客户端
backend/app/    API、文档处理、检索、练习与存储
backend/tests/  后端测试
supabase/       数据库迁移与访问策略
examples/       示例课程与学科测试 PDF
scripts/        本地启动、打包与验证工具
docs/           配置、架构、接口文档与截图
```

在仓库根目录执行：

```bash
(cd backend && .venv/bin/python -m pytest -q)
npm --prefix frontend run typecheck
npm --prefix frontend run build -- --webpack
```

`make check` 会运行以上全部检查，外加离线的打包测试。

浏览器检查与外部服务验证方法见[配置指南](docs/SETUP.zh-CN.md#验证)。本地运行后，可在 [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) 查看 API 文档。

## 当前进展

Cicada 仍是一个面向本地运行的早期项目。阅读、语料、讨论和报告已有演示模式及模拟供应商的自动化检查；真实 OpenAI、ElevenLabs、Docling OCR 和 Supabase 仍需使用实际凭据完成端到端验证，具体范围见带日期的[验证记录](docs/VERIFICATION.md)。

当前主要服务于中文母语者的英语学习。通用图表／公式理解、全双工语音、发音评分和多人协作尚未实现。界面会区分「已配置」与「测试通过」；真实 AI 调用失败会给出错误，不会偷偷换成演示回答。

## 项目文档

| 文档 | 内容 |
| --- | --- |
| [配置指南 — 中文](docs/SETUP.zh-CN.md) / [English](docs/SETUP.md) | 运行配置、可选服务、常见问题与验证方法 |
| [架构说明](docs/ARCHITECTURE.md) | 存储、检索、来源校验与会议状态 |
| [API 契约](docs/API_CONTRACT.md) | 接口与数据约定 |
| [验证记录](docs/VERIFICATION.md) | 已执行检查、验证范围与待完成工作 |
| [伙伴素材说明](docs/COMPANION_ASSETS.md) | 角色素材、生成记录与动画边界 |

发现问题，或有想练习的学习场景，欢迎[提交 Issue](https://github.com/AbugCcca/Cicada/issues)。报告问题时请附复现步骤，并说明使用的是演示还是真实模式；不要附密钥或私有课程材料。

## 本地千问、API 与白板

服务页新增「本地千问 3」与「我有 API」入口。粘贴地址、模型和密钥后，服务端加密保存，表单收起并清空密钥输入；文档 Worker 也会读取这份连接。会议和轻量复述新增白板，可输入文字、画图形/箭头/手绘、保存恢复及导出 PNG，发送后角色结合板书回应。文字模型读取文字与图形结构，手绘图片理解需另外配置支持图片的模型。详见[操作步骤与验证边界](docs/MODELS_WHITEBOARD.md)。
