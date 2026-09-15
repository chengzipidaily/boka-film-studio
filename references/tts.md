# 文本转语音（TTS）

博卡前端通过 `POST https://api.bonanai.com/api/film/v1/film/audio` 创建 TTS 任务。Bearer 认证和固定 `clientid` 与其他接口一致，`X-User-Id` 由网关注入，客户端不发送。

## 选择模型和音色

先查询当前音频模型与音色，不照搬示例值：

```bash
python3 scripts/boka_film.py models --kind audio
python3 scripts/boka_film.py list-voices --type system
python3 scripts/boka_film.py list-voices --type mine
```

从模型响应选择 `model_name`、`model_version` 和 `model_provider`；请求体的 `provider` 使用 `model_provider`，缺失时使用 `model_name`。从音色列表的 `data.voices` 选择 `voiceId`，写入请求体的 `voice_id`。自定义音色可通过 [voice.md](voice.md) 设计或克隆。

## 请求体

保存为 `tts.json`：

```json
{
  "model_name": "MiniMax",
  "model_version": "speech-2.8-hd",
  "provider": "MiniMax",
  "text": "清晨的阳光穿过树林，落在安静的小路上。",
  "voice_id": "VOICE_ID",
  "voice_name": "旁白",
  "project_id": "PROJECT_ID",
  "speed": 1,
  "pitch": 0,
  "vol": 1,
  "emotion": "calm"
}
```

`model_name`、`model_version`、`provider` 和 `text` 是非空字符串。文本最多 50000 个字符。`voice_id`、`voice_name` 和 `project_id` 为可选非空字符串；在项目内生成时传入实际 `project_id`，便于归属项目。

可选参数沿用前端范围：

| 字段 | 范围或枚举 | 默认值 |
| --- | --- | --- |
| `speed` | 0.5–2 | 1 |
| `pitch` | -12–12 | 0 |
| `vol` | 0–10 | 1 |
| `emotion` | `happy`、`sad`、`angry`、`fearful`、`disgusted`、`surprised`、`calm`、`fluent` | 不发送 |

模型支持时，文本可使用 `<#0.25#>` 形式表示停顿，时长范围为 0.01–99.99 秒，最多两位小数。部分模型还支持括号形式的语气或声音标记；以模型能力为准。

## 提交与查询

```bash
python3 scripts/boka_film.py create-audio --payload tts.json --dry-run
python3 scripts/boka_film.py create-audio --payload tts.json
python3 scripts/boka_film.py wait --task-id TASK_ID --interval 2 --max-wait 1200
```

从创建响应的 `data.id` 获取任务 ID。TTS 与其他生成任务共用 `GET /task/{task_id}`：`data.status` 为 `1` 表示进行中、`-1` 表示失败、`9` 表示成功。成功时读取 `data.result_url` 数组中的音频地址；失败时读取 `error_code` 和 `error_message`。

创建任务的 POST 只提交一次，不自动重试。任务成功后返回音频链接，并推荐用户下载到本地收听。
