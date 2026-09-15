---
name: boka-film-studio
description: 使用博卡电影云片场 API 创建云端项目、获取 TOS 临时凭证和上传素材、查询模型、生成图片、视频、音乐、语音和音色，支持 TTS、音频翻唱、音色设计与克隆、查询项目下全部生成任务及单个任务状态，并将图片或视频保存到项目画布。适用于用户要求通过博卡或 Boka 创建云端项目、制作图片、视频、音乐、配音、语音、音色或音频翻唱；仅编写提示词或文案时不调用 API。
---

# 博卡电影云片场

通过随附 `scripts/boka_film.py` 调用博卡 API。需要 Python 3.9+，所有命令仅依赖标准库。上传通过 TOS4 签名的 HTTP PUT 完成，无需 SDK 或额外客户端。

## 配置

从环境变量 `BOKA_API_KEY` 读取用户配置的 API Key。缺失时请用户配置；不把密钥写入脚本、请求 JSON、文档或输出。脚本不会自动读取 `.env`。
所有 API 请求发送 Bearer 认证和固定 `clientid: 98e4e8de3d6b43a79ad466354474d6d0`。

## 音乐生成与音频翻唱

音乐任务使用 [references/music.md](references/music.md) 中的独立嵌套请求格式，请求体无需传入或生成 `id`。先用 `models --kind music` 查询模型，再用 `create-music --payload music.json` 提交；翻唱也使用该命令，type 为 `music_upload_cover`。`X-User-Id` 由网关根据认证信息注入，客户端不添加该请求头，也不要求用户提供或推导用户 ID。

有本地翻唱素材时，先通过 `upload` 获得音频 URL，填入 `music_upload_cover.upload_url`。只有用户要求生成或翻唱时才提交；仅编写提示词、歌词或方案不调用生成 API。提交后读取返回的 `data.id`，使用统一的 `query` / `wait` 查询音乐或翻唱任务；所有生成任务均调用 `GET /task/{task_id}`，状态与结果字段见 [references/api.md](references/api.md#响应与轮询)。状态 `9` 表示生成成功，返回 `result_url` 中的音频链接并推荐下载到本地收听。

## 音色设计与克隆

需要设计或克隆音色时阅读 [references/voice.md](references/voice.md)。提示词设计使用 `voice-design`；音频样本克隆先用 `upload --key Audio/唯一名称.扩展名` 上传，再用 `voice-clone`。克隆模型先通过 `models --kind audio` 查询。两个接口都返回生成任务 ID，使用统一的 `query` / `wait` 轮询；成功后用 `list-voices --type mine` 获取新音色的 `voiceId` 和试听地址 `promptVoice`。客户端不发送 `X-User-Id`，由网关注入。

## 文本转语音（TTS）

需要配音或语音合成时阅读 [references/tts.md](references/tts.md)。先用 `models --kind audio` 查询音频模型，用 `list-voices` 选择系统或自定义音色，再通过 `create-audio --payload tts.json` 提交。请求体可指定音色、语速、音调、音量和情绪；有项目时传入 `project_id`。提交返回 `data.id` 后使用统一的 `query` / `wait`，状态 `9` 时读取 `result_url` 中的音频地址并推荐下载到本地收听。

## 图片、视频与画布工作流程

1. 按需阅读 [references/api.md](references/api.md)，选择图片、参考视频或首尾帧视频请求结构。
2. 使用 `models --kind image` 或 `models --kind video` 获取当前模型及能力，以响应为准选择版本、分辨率、比例和时长，保留大小写。示例不是当前能力清单。
3. 复用用户指定的 `project_id`（字符串）；需要新建云端项目时使用 `create-project --name "项目名称"`。从成功响应的 `data.id` 获取项目 ID，再用于生成请求；以字符串保留 ID。
4. 若生成需要本地参考素材，先阅读 [references/tos.md](references/tos.md)，用 `upload --file 本地路径` 上传并将返回的 `url` 填入对应参考字段。已有可访问 URL 可直接使用。将请求体保存为 JSON，运行 `create-image` 或 `create-video`。可先加 `--dry-run` 验证请求。用户已要求生成时直接提交；仅准备方案或提示词不提交。
5. 记录返回的 `data.id`，用 `query` 或 `wait` 查询。提交响应不代表生成完成；只有状态 `9` 表示成功。
6. 用户要查看某项目下的全部生成任务时，使用 `list-tasks --project-id 项目ID`；该接口与其他 film 接口统一使用线上 API 地址，详见 [references/api.md](references/api.md)。完整保留列表响应，不自行猜测筛选或分页参数。
7. 用户要求保存到画布时，阅读 [references/canvas.md](references/canvas.md)，查询目标画布及现有资源，准备节点数组，用 `save-canvas --project-id 项目ID --payload canvas.json` 保存，再查询核对。生成成功或 TOS 上传成功不代表已保存到画布；仅生成请求不默认写入画布。
8. 返回任务 ID、状态及成功响应中的 `result_url` 链接。任务成功后，推荐用户通过该链接将生成的图片或视频下载到本地查看。失败时报告 `error_code`/`error_message`。轮询超时保留任务 ID，后续继续查原任务。

命令中的脚本路径相对于本 Skill 目录；实际执行时使用该目录下的绝对路径。

```bash
python3 scripts/boka_film.py get-tos-token
python3 scripts/boka_film.py upload --file /absolute/path/reference.jpg --dry-run
python3 scripts/boka_film.py upload --file /absolute/path/reference.jpg
python3 scripts/boka_film.py create-project --name "春日短片" --dry-run
python3 scripts/boka_film.py create-project --name "春日短片"
python3 scripts/boka_film.py models --kind image
python3 scripts/boka_film.py models --kind video
python3 scripts/boka_film.py models --kind audio
python3 scripts/boka_film.py models --kind music
python3 scripts/boka_film.py create-music --payload music.json --dry-run
python3 scripts/boka_film.py create-music --payload music.json
python3 scripts/boka_film.py create-music --payload cover.json
python3 scripts/boka_film.py create-audio --payload tts.json
python3 scripts/boka_film.py voice-design --payload voice-design.json
python3 scripts/boka_film.py voice-clone --payload voice-clone.json
python3 scripts/boka_film.py list-voices --type mine
python3 scripts/boka_film.py create-image --payload image.json --dry-run
python3 scripts/boka_film.py create-image --payload image.json
python3 scripts/boka_film.py create-video --payload video.json
python3 scripts/boka_film.py list-tasks --project-id 123
python3 scripts/boka_film.py canvas-list --project-id 123
python3 scripts/boka_film.py canvas-resources --project-id 123
python3 scripts/boka_film.py save-canvas --project-id 123 --payload canvas.json --dry-run
python3 scripts/boka_film.py save-canvas --project-id 123 --payload canvas.json
python3 scripts/boka_film.py query --task-id TASK_ID
python3 scripts/boka_film.py wait --task-id TASK_ID --interval 10 --max-wait 1200
```

## 执行约束

- 本地素材通过临时凭证上传到 `god-chat` bucket；TOS 区域为 `cn-beijing`，不要使用 STS 元数据中的 `cn-north-1`。详见 [references/tos.md](references/tos.md)。
- 临时凭证只用于本次上传，不写进生成请求、对话或仓库。`get-tos-token` 默认脱敏，需要供其他程序读取时使用 `--output` 保存到受限文件。
- 创建项目和生成任务的 POST 只提交一次，不自动重试。请求超时或断连可能已创建项目或任务，先核查平台再决定是否重提。
- `wait` 默认最多等待 1200 秒，超时不取消远端任务。未知或空状态继续有界等待，不据此判断成功。
- API 业务码 `200` 仅代表请求成功；生成结果另看任务状态。脚本成功退出码为 0，错误/生成失败为 1，中断为 130。
