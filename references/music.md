# 音乐生成与上传音频翻唱

依据用户提供的接口与请求示例。全部默认使用现有线上 API 基础地址 `https://api.bonanai.com/api/film/v1/film`。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/models/music` | 查询音乐模型列表与能力 |
| POST | `/music` | 创建音乐生成或上传音频翻唱任务 |
| GET | `/task/{task_id}` | 查询音乐或音频翻唱任务，与其他生成任务共用 |

## 配置与请求

沿用 `BOKA_API_KEY` 的 Bearer 认证和固定 `clientid`。`X-User-Id` 由网关注入，客户端不得添加该请求头。模型查询、音乐生成和音频翻唱均无需用户提供用户 ID，也不从历史项目响应推导用户 ID。

```bash
python3 scripts/boka_film.py models --kind music
python3 scripts/boka_film.py create-music --payload music.json --dry-run
python3 scripts/boka_film.py create-music --payload music.json
python3 scripts/boka_film.py create-music --payload cover.json
```

模型查询与实际生成使用 API Key 认证。CLI 不提供 `--user-id` 参数，也不读取 `BOKA_USER_ID`。`--dry-run` 无需 API Key，仅校验并输出请求体、线上地址，不输出 Bearer 密钥。

先查询实时模型列表，再选择 provider、model_name 和 model_version。以下 Suno/V6 为用户示例，不代表所有账号当前都可使用。音乐请求与图片/视频的扁平字段格式不同：顶层含 `provider`、`type`，无需传入或生成 `id`，模型、提示词及音乐参数放在与 type 同名的对象中。不自动添加项目 ID、比例或分辨率。

## 音乐生成

保存为 `music.json`：

```json
{
  "provider": "suno",
  "type": "music",
  "music": {
    "model_name": "Suno",
    "model_version": "V6",
    "custom_mode": false,
    "instrumental": true,
    "prompt": "轻松舒缓的钢琴曲，适合清晨阅读"
  }
}
```

`instrumental: true` 表示纯音乐。`custom_mode` 和 `instrumental` 使用 JSON 布尔值，不使用字符串。请求体不需要 `id`，Skill 和脚本均不自动添加。接口未说明幂等保证，遇到结果不确定时先核查原请求，不盲目重新提交。

## 上传音频翻唱

保存为 `cover.json`，将 upload_url 替换成可访问的真实音频地址：

```json
{
  "provider": "suno",
  "type": "music_upload_cover",
  "music_upload_cover": {
    "model_name": "Suno",
    "model_version": "V6",
    "upload_url": "https://example.com/input.mp3",
    "custom_mode": true,
    "instrumental": false,
    "prompt": "[Verse]\n清晨的风轻轻吹过\n带走昨日的寂寞",
    "style": "Acoustic pop, warm female vocals",
    "title": "清晨",
    "vocal_gender": "f",
    "audio_weight": 0.65
  }
}
```

`upload_url` 是音频 URL 字符串，不是 URL 数组、Markdown 链接或本地路径。歌词中的换行保持为实际字符串换行（JSON 文件使用 `\n` 转义）。`style`、`title`、`vocal_gender` 和 `audio_weight` 按模型能力填写；示例为 `f` 和 `0.65`，完整枚举、数值范围及长度限制尚未提供，不自行规定。

如果只有本地音频，使用现有标准库 TOS 上传流程，按 [tos.md](tos.md) 获取 URL。显式给出唯一的 Audio 对象 key，例如：

```bash
python3 scripts/boka_film.py upload --file /absolute/path/input.mp3 --key Audio/UNIQUE_ID.mp3
```

用新生成的唯一值替换 `UNIQUE_ID`，将上传响应的 `url` 填入 `music_upload_cover.upload_url`。不需要额外 SDK。上传成功仅代表素材已存储，之后仍需提交 `/music`。

## 响应、后续查询与交付

两种任务都通过 `create-music` 提交一次，完整保留响应，不自动重试。从创建响应的 `data.id` 获取任务 ID；请求体无需传入或生成 `id`。

音乐和音频翻唱与图片、视频共用 `GET /task/{task_id}`，直接使用现有命令查询或轮询：

```bash
python3 scripts/boka_film.py query --task-id TASK_ID
python3 scripts/boka_film.py wait --task-id TASK_ID --interval 10 --max-wait 1200
```

统一状态与结果字段见 [api.md](api.md#响应与轮询)：`code: 200` 表示请求成功；`data.status` 为 `1` 表示进行中、`-1` 表示失败、`9` 表示生成成功。成功时读取 `data.result_url` 数组，失败时读取 `error_code` / `error_message`。提交成功只能报告已提交，生成完成后返回音频链接并推荐下载到本地收听。当前 `save-canvas` 只支持 image/video，不能直接提交音乐节点。
