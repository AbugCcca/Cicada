# 本地千问、API 连接与白板

更新：2026-10-18。现有课程、收藏、会议及档案保留。文本模型与语音服务分别配置。

![真实本地千问针对白板数值追问](screenshots/models-whiteboard/05-board-live-response.png)

## 本地千问 3

本机已通过 Ollama 下载 `qwen3:4b`（约 2.5 GB）并实际运行。模型文件在 `data/ollama-models/`，不进入源码包或 GitHub。该电脑为 Apple Silicon、24 GB 内存；其他设备的速度和适用模型大小需另行评估。

1. 关闭或重启电脑后，Mac 上在工程文件夹双击 **启动本地千问.command**，Linux 上在工程根目录运行 `make qwen`；它复用已运行的 Ollama，不删除原模型。新启动服务时仅监听本机 `127.0.0.1:11434`。
2. 用 `./scripts/dev.sh` 启动应用，打开「服务配置与测试 → 本地千问 3」。
3. 默认地址 `http://127.0.0.1:11434`、模型 `qwen3:4b`，保存后点击「测试实际调用」。不需要 API Key。

可在服务端 `.env` 设置全局默认：

```dotenv
CICADA_STORAGE_BACKEND=local
CICADA_AI_MODE=real
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3:4b
OLLAMA_CONTEXT_LENGTH=16384
OPENAI_TIMEOUT_SECONDS=180
```

模型名可修改。需要先安装对应模型，例如 `ollama pull qwen3:8b`；不要只修改输入框而未下载。本地启动脚本支持 `python3 scripts/local_qwen.py --model qwen3:8b`。模型运行在后端所在的电脑，手机浏览器不会在手机上运行千问。

## 使用已购买的 API

在同一页面选择「我有 API」，填写供应商提供的 **API 基础地址、模型名称、API Key**。基础地址不是购买页面的链接；可以粘贴以 `/v1/chat/completions` 或 `/v1/responses` 结尾的接口地址，保存时会规范化。连接方式可选兼容 Chat Completions 或 OpenAI Responses。

默认使用严格 JSON Schema。如果兼容供应商只支持 JSON 模式，可在高级设置选择 JSON 模式，后端仍执行结构、引用和项目事实校验；不符合结构会明确报错，不切换演示内容。Responses 适配始终使用 JSON Schema。并非所有供应商的“兼容 API”都支持这些能力，以主动测试和真实课程调用为准。

保存后表单收起、密钥输入清空，后续接口仅返回“密钥已保存”的布尔状态。没有将密钥写入浏览器 localStorage。服务器使用 Fernet 加密保存到所属用户的 `model_connection` 记录。更换地址或协议必须重新输入密钥，防止把旧密钥发往新服务。清除个人连接可恢复服务器默认配置。

API 和独立 Worker 每次任务读取当前用户连接，不需要因网页保存配置而重启。未开始的新操作使用新配置；已在运行的请求不会中途替换模型。保存与测试是两个步骤，配置存在不代表已连接。云端 API 可能计费；真实调用失败会保留错误及重试入口，不返回固定答案。

默认加密主密钥位于数据库旁的 `service-config.key`，权限为 0600。备份学习数据库时需安全备份这份文件；丢失后无法解密原 API Key。跨机器 API/Worker 需共享安全的 `MODEL_CONFIG_ENCRYPTION_KEY`。该值及数据库不进入 GitHub。

可选 Supabase：先应用 `202610180001_models_whiteboards.sql`；管理员还需通过 `MODEL_API_ALLOWED_HOSTS` 明确授权个人 API 可连接的供应商域名。原 RLS 和同用户外键继续适用。云端迁移和跨机器部署未实际验收，不应直接将本地服务当作开放的多人服务发布。

## 白板怎么用

进入「说给伙伴听」或项目会议，点击对话顶部 **白板**：

- 输入板书文字，放到白板；也可绘制方框、圆形、箭头与自由画笔。
- 选择与移动元素、修改文字/颜色、撤销、删除、清空或导出 PNG。
- 点击保存后，刷新和重新进入会议可恢复；关闭窗口前会尝试保存。未保存时刷新浏览器会提示。
- 填一句英语说明，再点「让伙伴看看」。白板版本与本轮发言关联，角色结合标签、结构、刚才的说明及必要课程片段回应。它仍计入正常会议轮数和时长。
- 白板窗口中显示当前角色回复，中文可展开，有效课程来源可以点击跳回原页。白板属于学生输入，不会被当作教材证据。

`qwen3:4b` 是文字模型。当前可理解板书文字、元素位置及箭头结构；不具备手绘图像、手写字 OCR 或视觉理解能力。纯画笔且没有文字时不能向文字模型提交。请给手绘添加文字说明。

若你配置了供应商确认支持图片的模型，在高级设置声明图片能力，白板可选择“本轮也发送白板图片”。快照由后端验证 PNG 尺寸与格式，并只发送给所选模型。**真实云端视觉效果尚未验证**，文字连接测试不等于图片识别测试。

这是单人、会议内的白板。没有多人实时协作、自动识别手写公式、自动把 AI 回复画成图或语音同步板书。AI 回复仍可能出错，需要结合课程原页核对。

## 检查与复现

```bash
# 后端
cd backend
.venv/bin/python -m pytest -q
cd ..
# 前端
npm --prefix frontend run typecheck
npm --prefix frontend run build -- --webpack
# 本地模型和页面已运行后：隔离账户、API、Worker、实际 Chrome + 本地千问
backend/.venv/bin/python scripts/run_ui_acceptance.py --provider local --browser browser-models-whiteboard.mjs
```

测试数据使用临时数据库和文件目录，不写入个人课程。API 密钥输入/隐藏与兼容协议通过模拟边界检查；本地千问使用真实模型实际推理。收费云端 API、云端视觉和真实语音仍需用户配置后另行验收。

官方接口依据：[Ollama 结构化输出](https://docs.ollama.com/capabilities/structured-outputs)、[Ollama Chat API](https://docs.ollama.com/api/chat)、[Qwen3:4b 模型](https://ollama.com/library/qwen3:4b)、[OpenAI 结构化输出](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat)。
