# 接口文档核实

核实日期：2026-10-03。以下为本次接入所用官方资料；服务账号、具体模型权限及声音质量需要部署者实际验证。

- OpenAI Responses 结构化输出：[Structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)。使用 `text.format.type=json_schema`、`strict=true`；服务端检查完成状态和本地数据结构，拒绝不存在的来源。
- OpenAI 录音转写：[File transcription](https://developers.openai.com/api/docs/guides/speech-to-text)。使用 `/v1/audio/transcriptions` multipart；转写先供学生确认，原始录音不长期保存。
- Supabase Auth：[Server-side authentication](https://supabase.com/docs/guides/auth/server-side)。服务端核验身份，不信任客户端提交的用户编号。
- Supabase 私有存储：[Storage access control](https://supabase.com/docs/guides/storage/security/access-control)。私有 bucket 和用户目录权限，原 PDF 经鉴权读取。
- Supabase Queues：[PGMQ](https://supabase.com/docs/guides/queues/pgmq)。独立 Worker 消费任务；可见性超时、持久状态和幂等记录共同处理重试。
- Docling：[Document converter](https://docling-project.github.io/docling/reference/document_converter/)。文档项目 `prov.page_no` 保留原页来源；可选安装模型较重，本地文本提取方案单独标注。
- ElevenLabs：[Create speech](https://elevenlabs.io/docs/api-reference/text-to-speech/convert)、[Voice speed](https://elevenlabs.io/docs/help-center/product/core-capabilities/text-to-speech/can-i-change-the-pace-of-the-voice)。使用服务器端 `xi-api-key`、配置 `voice_id/model_id`；仅已试听验证的声音开放。

声音速度字段的支持因模型而异，需选择支持该字段的模型并实际试听；未验证声音不会显示为可用口音。
