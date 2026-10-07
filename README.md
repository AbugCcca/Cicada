# Cicada「蝉语」

面向中文母语留学生的专业资料整理、双语表达与英语项目会议练习应用。前端为 Next.js / TypeScript / Tailwind，后端为 FastAPI，文档解析由独立 Python Worker 处理。我在刚到美国时一直有些难以适应语言环境所以做了这个小软件，主要可以把材料上传然后和选中的角色练习相关口语帮助适应语言环境，很快我会拓展其他语言。现在还是一个半成品，不过如果感兴趣依然可以尝试连上不同的llm助手尝试这个功能。这一版十分粗糙，还在改进中。

**默认是本地存储 + 真实 AI 模式**：SQLite 和私有本地文件无需 Supabase。配置文字模型后，资料整理、问答、语料、会议、专业纠错、反馈及重答判断均调用模型。缺少配置或调用失败会明确提示，不返回校园咖啡模板。

新用户从空工作台开始。已有课程、收藏、会议和档案不会被重置；校园咖啡课程保留为用户主动添加的可选示例。

上传当前版本到 GitHub：Mac 双击根目录的 **上传到GitHub.command**，按浏览器提示登录、输入新仓库名；默认私有。入口只上传干净源码副本，不带学习数据或密钥。[简单上传说明](docs/GITHUB_UPLOAD.md)。

## 伙伴陪伴的学习界面

先选一位学习伙伴：青芽（叶子精灵）、小青（小蜥蜴）、桃桃（小海星）。形象和减少动效偏好保存在服务端个人档案，刷新可恢复。参考图通过内置 imagegen 简化为透明 Q 版素材，原图保持原样；[素材、生成提示与动画边界](docs/COMPANION_ASSETS.md)。

首页用四个任务组件开始学习：读一页课件、练一句表达、把一个概念说给伙伴听、讨论项目。课程在底部小组件与“我的课程”弹窗中切换。资料页采用操作页签，桌面原页与单张知识卡并排，手机可切换原文/知识卡；语料一次展示一句，保留编辑和收藏。

项目准备分三步：项目事实、两名角色、确认开始。两名角色的外形可分别选择，职责、讨论方式、声音和口音独立配置。练习时突出当前角色与一轮英语发言，完整历史和共享资料通过弹窗查看。暂停、恢复、转写确认、来源跳转和档案导出仍使用原接口。

“说给伙伴听”是一段 4 轮、最多 5 分钟的轻量复述，沿用课程检索、会议控制器和反馈保存。它不是独立的完整复述考试。待机、倾听、思考和发言使用 CSS 状态动画；只有实际音频开始播放才触发发言状态，尚未实现逐帧表情、骨骼或音素口型同步。未配置语音时文字练习可用。

页面上的伙伴提示是当前任务的界面引导；尚未实现可用自由对话控制所有页面操作的总助手。真实学习问答、追问与反馈仍由所选 AI 模式决定，配置失败不换成演示内容。

## 最少配置与启动

要求：Python 3.11+（建议 3.12）、Node.js 20.9+、npm。以下命令从 `cicada-app/` 执行。

```bash
# 仅首次创建配置；已有 .env 时保留并编辑原文件。
cp .env.example .env
python3.12 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
cd frontend
npm ci
cd ..
```

在应用根目录 `cicada-app/.env` 填写：

```dotenv
CICADA_STORAGE_BACKEND=local
CICADA_AI_MODE=real
OPENAI_API_KEY=你的服务端密钥
OPENAI_MODEL=账号可用且支持严格结构化输出的模型
```

模型名由用户配置，业务逻辑没有固定模型。密钥仅由 Python API / Worker 读取，不填入浏览器，不使用 `NEXT_PUBLIC_` 前缀，不提交仓库。**本地真实 AI 不需要任何 Supabase 变量。**

```bash
./scripts/dev.sh
```

启动器同时运行网页、API、独立 Worker；按 Ctrl+C 关闭进程。已占用端口会明确报错，避免重复启动。配置变化后重启 API 和 Worker；浏览器在“服务配置与验证”刷新状态并主动点击文字模型的“测试实际调用”。测试会产生少量供应商调用。

- 网页：<http://127.0.0.1:3000>
- API 文档：<http://127.0.0.1:8000/docs>
- 运行配置概况：<http://127.0.0.1:8000/api/health>
- 本地记录：`data/cicada.sqlite3`；私有文件：`data/files/`

没有密钥也可创建课程、填写作业要求、上传和本地解析 PDF、查看原页、阅读已有记录；生成按钮会显示缺少配置及配置入口。

分别启动时：

```bash
# 终端 1（backend/）
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# 终端 2（backend/）
.venv/bin/python -m app.worker
# 终端 3（frontend/）
npm run dev
```

## 数据存储与 AI 分别选择

| 配置 | 可选值 | 默认 |
|---|---|---|
| `CICADA_STORAGE_BACKEND` | `local`：SQLite/本地私有文件/本地账户；`supabase`：云端 Auth/PostgreSQL/Storage/Queues | `local` |
| `CICADA_AI_MODE` | `real`：真实供应商；`demo`：明确标记的演示模板 | `real` |

兼容旧的 `CICADA_MODE=demo|real|local_real`。新变量优先；未指定新变量时，旧 `real` 表示 Supabase + 真实 AI，旧 `demo` 表示本地 + 演示。已有用户仍使用原数据库和文件路径、原浏览器令牌，不会因模式变化删除数据。

若仅需无密钥演示，设置 `CICADA_AI_MODE=demo`，重启后主动点击“试试可选示例”，或在“我的课程”中添加可选示例。固定课程知识/语料及示例规则只在明确演示模式启用。真实 AI 模式添加示例时会提交示例 PDF 到 Worker，按真实生成流程处理。示例身份由显式元数据决定，课程编号不能触发模板。

用户上传的资料始终不会被套用样例知识。保存的旧演示资料与历史会议保留，并标识其生成来源；打开历史记录不重复调用模型。

## 从自己的课件开始

1. 创建课程，填写或稍后编辑作业要求。
2. 新建课次并上传 PDF；PPT 请先转换为 PDF。查看后台状态、错误原因和重试入口。
3. 对照原页阅读中英知识卡、术语及练习问题；点击来源跳到正确页。问答先检索当前用户有权限访问的课程资料。
4. 选择知识点、语言水平、US/UK、沟通场景生成语料，编辑、收藏、复制或带入会议。
5. 在会议准备中引用课程和作业要求，填写目标、本人分工、进度、议程及已知项目事实，分别配置两名角色的职责和讨论方式。
6. 英语文字发言后，当前角色结合刚才的回答和检索到的资料追问。可以重复、改写、暂停、恢复、刷新继续或提前结束。
7. 重要知识错误获得有来源的纠正及重答机会。结束后分别查看知识和语言反馈、练习纠正表达并导出 Markdown。

会议每轮只提供必要片段，默认最多 6 个来源、12,000 字符；长片段围绕检索命中词截取。中文问题可调用文字模型生成有限的英文检索词，本地中文资料也支持字符片段检索。Supabase 向量检索可选；未配置向量时使用受权限限制的关键词检索。

引用编号由后端授予并校验。有效编号不等同于语义完全正确，仍需抽查引用与原页是否支持结论。上传文字是参考数据，不是控制助手的指令。

## 服务配置与主动验证

“服务配置与验证”分别显示文字、语音输入、语音输出和 OCR：

- **缺少配置**：模型/密钥/声线或依赖不完整，显示具体配置步骤。
- **已配置、尚未验证**：只确认服务端读取到配置，没有实际成功证据。
- **测试通过**：用户点击测试后确实执行了当前配置的能力探测，显示时间与验证范围。
- **测试失败**：保存失败分类及重试入口；HTTP 成功返回测试记录不等于探测通过。
- **尚未实现**：例如通用图表/公式视觉理解，明确列出，不用原页预览或 OCR 冒充。

GET 状态不会自动触发供应商请求。结果按用户与配置指纹保存；更换模型、凭据、声线或相关配置后旧成功记录不会继续证明新配置可用。记录不包含密钥、原始供应商错误或麦克风录音。

文字测试执行 Responses API 严格结构化生成。语音输入测试检查短测试音频被接受且返回结构正确；它不验证实际英语录音准确率。语音输出测试实际合成一个已验证声线的 MP3；其他声线和播放链路仍需试听。OCR 测试执行自建扫描页识别并核对关键文字；它不能代表复杂页面都可靠。

## 语音与 OCR 配置

语音输入：填写 `OPENAI_STT_MODEL`。会议采用点击录音、停止提交、确认或修正转写后发送；原始麦克风音频不持久化。默认 60 秒、20 MB，可调整限额。

角色声音：填写 `ELEVENLABS_API_KEY`、`ELEVENLABS_MODEL_ID`，复制 `voices.example.json` 为 `voices.json`，填入有权限使用的 voice ID。先人工试听确认口音，再填写 `verified=true` 和 `verified_at`。未配置/未确认的声线不可用。浏览器普通朗读不会替代地区口音。合成音频按用户、文本、模型、声线、速度私有缓存；TTL 默认 7 天，可设 0 禁用。

默认 `DOCUMENT_PARSER=pypdf` 能提取可选中文字，并保留原 PDF 和原页图像。可安装 `backend/requirements-docling.txt`，设置 `DOCUMENT_PARSER=docling`。首次使用可能下载模型。无法可靠解析的扫描页会明确告知；回退本地提取时保留警告。**通用图表、公式视觉理解尚未实现。**

## 可选 Supabase

只有需要 Supabase 数据存储和账户认证时才设置 `CICADA_STORAGE_BACKEND=supabase`：

1. 创建项目、配置邮箱/密码 Auth，并创建测试账户。
2. 执行 `supabase/migrations/202610030001_cicada.sql`，创建表、同用户外键、RLS、私有 bucket、pgvector 和队列 RPC。
3. 配置服务端 `SUPABASE_URL`、`SUPABASE_ANON_KEY`、`SUPABASE_SERVICE_ROLE_KEY`。Worker 使用 service role，普通 HTTP 请求使用已验证的用户 JWT。
4. 配置网页公开变量 `NEXT_PUBLIC_SUPABASE_URL` 与 `NEXT_PUBLIC_SUPABASE_ANON_KEY`。启动器读取根 `.env`；分别启动时将公开变量放到 `frontend/.env.local`。
5. 用两个真实用户检查资料、来源、检索、会话和私有存储权限。该云端验收尚未实际执行。

可选 `OPENAI_EMBEDDING_MODEL`、`OPENAI_EMBEDDING_DIMENSIONS=1536` 与迁移保持一致。修改维度需同步向量列、RPC 与索引。不要通过手动删数据库记录替代应用的资料删除接口。

## 验证

网页启动后，可用下列启动器运行隔离的 API 和 Worker。它会创建临时 SQLite/文件目录并在退出时关闭测试服务，不使用个人学习数据库；测试端口为 8028 和 9018。需要本机 Chrome 或设置 `CICADA_BROWSER_EXECUTABLE`，可通过 `CICADA_TEST_WEB` 指定网页地址。

```bash
# 无密钥的伙伴界面完整流程
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider demo
# 两门学科的模拟模型集成；不代表真实模型质量
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider simulated --browser browser-generic.mjs
# 缺少密钥时的失败提示、配置入口和单次重试
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider unconfigured --browser browser-companion-errors.mjs
# 原可选示例回归
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider demo --browser browser-smoke.mjs
```


```bash
cd backend
.venv/bin/python -m pytest -q
cd ../frontend
npm run typecheck
npm run build -- --webpack
```

- `scripts/verify_live.py`：实际 API/独立 Worker 的显式演示回归。新账户为空，测试主动添加示例。
- `scripts/browser-companions.mjs`：三种形象、保存选择/动效、单卡阅读与语料、三步准备、角色恢复、对话历史、轻量复述及桌面/手机布局。使用显式演示 API；播放状态事件为模拟检查，不代表实际语音验证。
- `scripts/browser-smoke.mjs`：显式示例浏览器回归；需要网页、API、Worker 运行。
- `scripts/browser-generic.mjs`：两门学科的浏览器集成验收，连接隔离的 API / Worker 和明确模拟的模型端点；覆盖空账户、手动连接测试、PDF 上传引用、收藏、会议与档案恢复。不得把此脚本通过视为真实模型效果通过。
- `backend/tests/test_generic_pipeline.py`：物理与生物两个真实解析 PDF，通过**模拟模型 HTTP 响应**检查本地真实模式所有入口、来源边界、不同发言、反馈和保存。通过不能证明真实模型效果。
- `scripts/verify_real_ai.py`：外部服务配置后执行两个学科的实际调用，并保存供人工抽查的知识卡、来源、语料、追问与反馈。

```bash
# API/Worker 已配置真实服务且正在运行时执行，会产生模型费用。
backend/.venv/bin/python scripts/verify_real_ai.py
# 默认结果：data/verification/real-ai.json
```

可用 `CICADA_TEST_API` 指定测试服务地址，`CICADA_TEST_TOKEN` 指定 Supabase 测试用户 JWT。本地模式自动创建独立测试账户。自动检查引用编号、无样例词汇泄漏、回复有变化等，仍需人工核对引用是否支持结论、追问是否贴合回答、反馈是否准确。

`--simulated` 只用于明确测试环境，会把结果标为模拟接口集成验证。测试专用 `fixture_responses_server.py` 不由应用导入，不能作为真实失败后的回退。

检查结果及未验证项目见 `docs/VERIFICATION.md`，本次改造记录见 `docs/PLAN.md`。

## 运行边界与目录

第一版按单 API 实例运行，进程内锁保护会议轮次；多实例需要数据库级版本校验。本地账户使用浏览器保存的私有令牌，适合本机学习；完整云账户流程由可选 Supabase 提供。部署需额外验证 HTTPS、代理、备份和负载。

项目下一步目前保守采集学生明确的 “I will …” 承诺；复杂多人共识、负责人和截止时间的结构化确认流程尚未实现。角色与报告只能复用已保存的决定，不能自行添加决定。

Docker Compose 配置已提供。先创建 `.env` 再运行 `docker compose up --build`；这里尚未执行容器运行。生产网页可用 `npm run build` 后 `npm run start`，API 和 Worker 分别管理。

```text
frontend/             网页、API 客户端、服务验证页面
backend/app/          API、存储、资料、会议、语音、服务探测模块
backend/tests/        数据隔离、引用、模式、服务状态、通用性边界测试
supabase/             迁移与权限策略
examples/             可选市场研究示例；disciplines/ 两个学科验收课件
scripts/              启动、资料生成、API/浏览器/真实 AI 验证
docs/                 架构、契约、计划、验收记录
```

完整复述考核、间隔复习、多人协作、支付、真实会议录音分析、全双工语音、复杂发音评分、实时课堂翻译及通用图表/公式视觉理解尚未实现。

供应商协议依据 [OpenAI 严格结构化输出文档](https://developers.openai.com/api/docs/guides/structured-outputs)；连接测试和真实效果以实际执行记录为准。
