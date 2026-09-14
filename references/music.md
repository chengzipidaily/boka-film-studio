# 音乐生成与上传音频翻唱

依据用户提供的接口与请求示例。全部默认使用现有线上 API 基础地址 `https://api.bonanai.com/api/film/v1/film`。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/models/music` | 查询音乐模型列表与能力 |
| POST | `/music` | 创建音乐生成或上传音频翻唱任务 |

## 配置与请求

沿用 `BOKA_API_KEY` 的 Bearer 认证和固定 `clientid`。音乐生成请求额外发送 `X-User-Id`，通过 `--user-id` 或 `BOKA_USER_ID` 提供，命令参数优先。使用实际用户 ID，不照搬示例 `123`，也不从项目 ID 推导。

```bash
python3 scripts/boka_film.py models --kind music
python3 scripts/boka_film.py models --kind music --user-id USER_ID
python3 scripts/boka_film.py create-music --payload music.json --dry-run
python3 scripts/boka_film.py create-music --payload music.json --user-id USER_ID
python3 scripts/boka_film.py create-music --payload cover.json --user-id USER_ID
```

模型查询不强制用户 ID；配置后会发送。真正提交生成任务时必须提供用户 ID；`--dry-run` 无需 API Key 或用户 ID，仅校验并输出请求体、线上地址以及已提供的 X-User-Id，不输出 Bearer 密钥。

先查询实时模型列表，再选择 provider、model_name 和 model_version。以下 Suno/V6 为用户示例，不代表所有账号当前都可使用。音乐请求与图片/视频的扁平字段格式不同：顶层含 `id`、`provider`、`type`，模型、提示词及音乐参数放在与 type 同名的对象中。不自动添加项目 ID、比例或分辨率。

## 音乐生成

保存为 `music.json`：

```json
{
  "id": "suno-music-001",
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

`instrumental: true` 表示纯音乐。`custom_mode` 和 `instrumental` 使用 JSON 布尔值，不使用字符串。新请求用新的业务 id，例如带 UUID 的 `suno-music-<uuid>`；不要反复复用文档示例 id。接口未说明幂等保证，遇到结果不确定时先核查原请求，不盲目重新提交。

## 上传音频翻唱

保存为 `cover.json`，将 upload_url 替换成可访问的真实音频地址：

```json
{
  "id": "suno-cover-001",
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

两种任务当前都通过 `create-music` 提交一次，完整保留响应，不自动重试。CLI 沿用已有 `code: 200` 业务成功封装；音乐提交响应示例、完成状态、结果字段及查询协议尚未提供，需以实际返回和补充文档为准。

不要假定请求体的 `id` 就是服务端查询任务 ID，也不要未经确认直接将音乐任务套入现有图片/视频的 `query`/`wait` 状态协议。提交成功只能报告已提交；获得明确完成状态和结果地址后再报告音乐生成成功。返回音频链接并推荐下载到本地收听。当前 `save-canvas` 只支持 image/video，不能直接提交音乐节点。
