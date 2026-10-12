# 配置与排错指南

[English](SETUP.md) · **简体中文** · [返回 README](../README.zh-CN.md)

首次安装和体验请先看[快速开始](../README.zh-CN.md#快速开始)。除非另有说明，下文路径均相对于仓库根目录，终端命令适用于 macOS / Linux。

## 存储和 AI 分开选择

| 配置 | 可选值 | 默认值 |
| --- | --- | --- |
| `CICADA_STORAGE_BACKEND` | `local`：SQLite、私有文件和本地账户；`supabase`：云端 Auth、PostgreSQL、Storage 和 Queues | `local` |
| `CICADA_AI_MODE` | `real`：配置的模型服务；`demo`：明确标记的演示内容 | `real` |

本地存储可以直接搭配真实 AI，无需 Supabase。没有模型凭据时，仍能创建课程、填写要求、上传并本地解析文字 PDF、查看已保存的记录；新的 AI 生成需要配置服务。

演示模式的新账户也是空的，点击首页「试试可选示例」才会添加示例课程。个人上传资料可以解析，但不会被套用示例课程的知识卡。真实模式添加示例时，示例 PDF 也会通过 Worker 和真实 AI 生成流程处理。

旧变量 `CICADA_MODE` 仍然兼容：`demo` 对应本地＋演示，`local_real` 对应本地＋真实 AI，`real` 对应 Supabase＋真实 AI。显式填写的新配置优先于对应旧值。切换模式不会删除已有数据，也不会把过去的演示结果改标成真实模型输出。

## 服务与本地进程

API 和 Worker 读取根目录 `.env`；启动器会把相关公开配置和代理设置传给 Next.js。修改配置后需要重启。

| 本地地址 | 用途 |
| --- | --- |
| `http://127.0.0.1:3000` | 网页 |
| `http://127.0.0.1:8000/docs` | 可交互的 API 文档 |
| `http://127.0.0.1:8000/api/health` | 运行配置概况 |

`./scripts/dev.sh` 会启动三个进程，并检查端口是否被占用。也可以分别在三个终端中启动：

```bash
# 终端 1：在 backend/ 中执行
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
# 终端 2：在 backend/ 中执行
.venv/bin/python -m app.worker
```

```bash
# 终端 3：在 frontend/ 中执行
npm run dev
```

单独启动前端时，将需要的 `NEXT_PUBLIC_*` 和代理配置放在 `frontend/.env.local`；使用启动器时统一放在根目录 `.env`。修改端口时，保持 `CICADA_WEB_PORT`、`CICADA_API_PORT`、`API_INTERNAL_URL` 和 `CORS_ORIGINS` 一致。

## 检查服务是否可用

在应用中打开「服务配置与测试」，分别查看和测试文字生成、语音输入、语音输出及 OCR。读取状态不产生供应商请求，主动运行测试会实际调用服务，可能产生费用。

- **缺少配置：** 必需参数或依赖尚未准备好。
- **已配置、尚未验证：** 服务端已读到参数，但没有成功请求记录。
- **测试通过／失败：** 已实际运行一次探测，保留时间和范围。更换相关密钥、模型或声线后，原验证记录不再有效。
- **尚未实现：** 当前未提供的能力，例如通用图表／公式理解。

文字测试检查严格结构化生成；语音输入测试检查短测试音频被接受且响应结构正确；语音输出测试为一个已确认声线合成 MP3；OCR 测试核对自建扫描页中的已知文字。这些探测不能证明课程答案准确、你的录音转写可靠、所有声线口音正确或复杂页面都能识别。

## 可选语音

要录音回答，在 `OPENAI_API_KEY` 之外填写 `OPENAI_STT_MODEL`。操作流程是 **录音 → 停止 → 确认或修改转写 → 发送**。Cicada 不持久保存原始麦克风音频。默认上限为 60 秒和 20 MB，可通过 `MAX_RECORD_SECONDS` 与 `MAX_AUDIO_MB` 调整。

要使用角色声音：

1. 填写 `ELEVENLABS_API_KEY` 和 `ELEVENLABS_MODEL_ID`。
2. 将 `voices.example.json` 复制为 `voices.json`，填入你有权访问的声线 ID。
3. 人工试听确认口音，再填写 `verified=true` 和 `verified_at`。
4. 重启 API 与 Worker，执行语音输出测试，并在应用中试听播放。

未配置或未确认的声线不可用，浏览器普通朗读不会替代已验证的地区声线。合成音频按用户、文本、模型、声线和速度私有缓存；`TTS_CACHE_TTL_SECONDS` 默认七天（`604800`），设为 `0` 可关闭缓存。缓存过期会在请求该音频时检查。

## PDF 解析与可选 OCR

默认 `DOCUMENT_PARSER=pypdf` 提取可选中文字，同时保留原 PDF 并渲染原页预览。PowerPoint 文件需要先转成 PDF。上传默认限制为 25 MB、200 页，对应 `MAX_UPLOAD_MB` 和 `MAX_DOCUMENT_PAGES`。

启用可选 Docling 解析器：

```bash
backend/.venv/bin/python -m pip install -r backend/requirements-docling.txt
```

在 `.env` 中设置 `DOCUMENT_PARSER=docling`，然后重启。首次使用可能下载模型。运行 OCR 测试后，还应检查自己的扫描页。解析失败和回退本地提取都会保留警告。通用图表与公式的语义理解尚未实现。

## 可选 Supabase

只有需要云端账户和存储时，才需要完成这一节。

1. 创建 Supabase 项目，启用邮箱／密码 Auth，创建测试账户。
2. 执行 [`supabase/migrations/202610030001_cicada.sql`](../supabase/migrations/202610030001_cicada.sql)，建立表、同用户关联、RLS、私有 bucket、向量支持与队列函数。
3. 在根目录 `.env` 设置 `CICADA_STORAGE_BACKEND=supabase`、`SUPABASE_URL`、`SUPABASE_ANON_KEY` 和 `SUPABASE_SERVICE_ROLE_KEY`。Worker 使用 service role，普通 HTTP 数据访问使用已验证用户的 JWT。
4. 为前端设置 `NEXT_PUBLIC_SUPABASE_URL` 和 `NEXT_PUBLIC_SUPABASE_ANON_KEY`。绝不能通过 `NEXT_PUBLIC_*` 变量暴露 service-role 密钥。
5. 正式使用前，用两个独立用户核查资料、引用、检索、会话和私有存储的隔离。

可选向量检索使用 `OPENAI_EMBEDDING_MODEL`。默认 `OPENAI_EMBEDDING_DIMENSIONS=1536` 与迁移一致；修改维度时，还需要同步向量列、RPC 和索引。不配置嵌入时使用受权限限制的关键词检索。目前尚无真实 Supabase 环境的完整验证记录。

## 数据与部署

- 本地记录位于 `data/cicada.sqlite3`，上传文件和页面素材位于 `data/files/`，备份时应一起保留。
- API 密钥留在 Python 服务中。不要提交 `.env`、`voices.json` 或学习数据，仓库忽略规则已将它们排除。
- 真实 AI 会将相关课程文本和练习内容发送到配置的模型端点；语音输入向转写服务发送音频，语音输出向合成服务发送文本。本地数据库并不意味着这些请求离线完成。
- 来源编号会与当前可访问的课程页面校验；这能检查来源存在且有权限，但仍应对照原页判断结论是否得到支持。
- 本地账户使用保存在浏览器中的私有令牌，适合个人本机使用。目前的会议锁只在单个 API 进程内生效，多 API 实例需要数据库级并发控制。

项目提供 Docker Compose 配置，先创建 `.env` 再运行 `docker compose up --build`。已有检查尚未验证容器运行或公网部署；公开托管还需要验证 HTTPS、代理、备份和负载。生产前端可在 `frontend/` 中运行 `npm run build` 后执行 `npm run start`，API 和 Worker 单独管理。

## 常见问题

| 现象 | 检查方法 |
| --- | --- |
| 生成按钮提示需要配置 | 检查 `CICADA_AI_MODE`、`OPENAI_API_KEY` 和 `OPENAI_MODEL`，重启后测试文字模型。真实模式不会回退到演示答案。 |
| 首页没有课程 | 新账户默认就是空的，创建课程或主动添加可选示例即可。 |
| PDF 一直排队 | 确认独立 Worker 正在运行，且与 API 读取同一份 `.env`；重试前先查看资料错误详情。 |
| 扫描页提取不到文字 | 尝试可选 Docling 解析器并核对 OCR 结果。能显示原页不代表 OCR 已成功。 |
| 无法使用语音按钮 | 检查 STT 配置，或 ElevenLabs 凭据、模型和经过人工确认的声线。仍可继续文字练习。 |
| 启动时提示端口被占用 | 关闭之前的服务，或一起调整端口、代理与 CORS 配置。 |
| 修改配置后请求失败 | 重启服务并重新测试；旧的成功记录不能证明新配置有效。 |

## 验证

后端测试、类型检查与生产构建命令见 [README](../README.zh-CN.md#本地开发)。浏览器验收需要先启动网页；下面的启动器会运行隔离的 API 和 Worker，使用临时存储及 8028、9018 端口，不使用个人学习数据库。

```bash
# 伙伴界面：明确的演示内容
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider demo

# 两学科集成：模拟供应商
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider simulated --browser browser-generic.mjs

# 缺配置时的错误与重试
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider unconfigured --browser browser-companion-errors.mjs

# 原可选示例流程
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider demo --browser browser-smoke.mjs
```

需要本机 Chrome，或设置 `CICADA_BROWSER_EXECUTABLE`。网页地址可通过 `CICADA_TEST_WEB` 调整。演示与模拟测试检查应用流程，不代表真实模型质量或实际语音效果。

配置好真实服务，并启动 API 与 Worker 后，下面的命令会对两个学科发起供应商实际调用，产生费用：

```bash
backend/.venv/bin/python scripts/verify_real_ai.py
```

结果默认写入 `data/verification/real-ai.json`。可用 `CICADA_TEST_API` 修改 API 地址，或用 `CICADA_TEST_TOKEN` 提供 Supabase 测试用户 JWT。本地模式会创建独立测试账户。需要人工核对引用是否支持结论、追问是否贴合回答、反馈是否准确。`--simulated` 仅用于明确的模拟测试环境。

历史执行结果及尚待验证的服务见[验证记录](VERIFICATION.md)。更详细的工程信息见[架构说明](ARCHITECTURE.md)、[API 契约](API_CONTRACT.md)和[源码打包说明](GITHUB_UPLOAD.md)。
