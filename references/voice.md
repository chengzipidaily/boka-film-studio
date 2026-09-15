# 音色设计与克隆

以下协议来自博卡前端的实际调用。所有地址默认走线上 API 网关；Bearer 认证和固定 `clientid` 与其他接口一致，`X-User-Id` 由网关注入，客户端不发送。

| 方法 | 线上地址 | 用途 |
| --- | --- | --- |
| GET | `https://api.bonanai.com/api/film/v1/film/models/audio` | 查询音频模型 |
| POST | `https://api.bonanai.com/api/film/v1/voices/design` | 用提示词和试听文本设计音色 |
| POST | `https://api.bonanai.com/api/film/v1/voices/clone` | 用音频样本克隆音色 |
| POST | `https://api.bonanai.com/api/film/v1/voices?page=1&pageSize=20` | 查询音色列表 |
| GET | `https://api.bonanai.com/api/film/v1/film/task/{task_id}` | 查询设计或克隆任务 |

## 提示词设计音色

保存为 `voice-design.json`：

```json
{
  "prompt": "温暖自然的青年女声，语速平稳，适合纪录片旁白",
  "previewText": "清晨的阳光穿过树林，落在安静的小路上。"
}
```

两个字段均为非空字符串。提交并轮询：

```bash
python3 scripts/boka_film.py voice-design --payload voice-design.json --dry-run
python3 scripts/boka_film.py voice-design --payload voice-design.json
python3 scripts/boka_film.py wait --task-id TASK_ID --interval 2 --max-wait 240
```

## 音频样本克隆音色

本地样本先上传到 TOS 的 `Audio` 目录：

```bash
python3 scripts/boka_film.py upload --file /absolute/path/sample.wav --key Audio/UNIQUE_ID.wav
python3 scripts/boka_film.py models --kind audio
```

将上传响应的 `url` 和模型列表中的实际 `model_version` 写入 `voice-clone.json`：

```json
{
  "originVoice": "https://god-chat.tos-cn-beijing.volces.com/Audio/UNIQUE_ID.wav",
  "model": "speech-2.8-hd",
  "needNoiseReduction": false,
  "needVolumeNormalization": false
}
```

`originVoice` 必须是可访问的 HTTP(S) 音频地址；`model` 为非空字符串；两个处理开关必须使用 JSON 布尔值。接口还接受可选字符串字段 `text`。使用用户有权使用的音频样本。

```bash
python3 scripts/boka_film.py voice-clone --payload voice-clone.json --dry-run
python3 scripts/boka_film.py voice-clone --payload voice-clone.json
python3 scripts/boka_film.py wait --task-id TASK_ID --interval 2 --max-wait 240
```

## 获取生成后的音色

设计和克隆接口的成功响应从 `data.id` 读取任务 ID。通过统一任务接口轮询到 `data.status: 9` 后，查询“我的音色”：

```bash
python3 scripts/boka_film.py list-voices --type mine --page 1 --page-size 20
python3 scripts/boka_film.py list-voices --type mine --keyword "旁白"
```

`--type` 支持 `system`、`mine`、`favorites`。列表响应的 `data.voices` 中，`voiceId` 用于后续语音合成，`voiceName` 是展示名称，`promptVoice` 是试听音频地址。任务成功后仍要查询音色列表以取得可用音色信息；返回试听链接并推荐下载到本地查看。

创建音色任务的 POST 只提交一次。提交成功只表示任务已创建；状态 `9` 才表示完成，`-1` 时读取 `error_code` 和 `error_message`。
