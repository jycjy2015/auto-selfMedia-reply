# 核心 API

## AutoReplyEngine

常用方法：
- `start()`
- `stop()`
- `search_posts(platform, keywords, limit=10)`
- `generate_reply(post, persona=None)`
- `send_reply(post, reply)`
- `preview_platform_session(platform, keywords, browser_manager)`
- `preview_manual_login(platform, browser_manager)`
- `manual_login_handoff(platform, browser_manager)`
- `readonly_home(platform, browser_manager)`
- `readonly_search(platform, keyword, browser_manager, limit=10)`
- `prepare_reply_review(post, reply, browser_manager=None)`
- `prepare_batch_reply_reviews(platform, keyword, browser_manager, limit=3, persona=None)`
- `prepare_multi_keyword_reply_reviews(platform, keywords, browser_manager, limit_per_keyword=1, persona=None)`
- `get_provider_status()`
- `get_stats()`

## CLI

支持的命令：
- `python main.py demo`
- `python main.py doctor [--output-dir PATH] [--json] [--md] [--html]`
- `python main.py manual-login <platform>`
- `python main.py review-draft <platform> <keyword> [--persona NAME] [--output-dir PATH] [--limit N]`
- `python main.py review-draft-batch <platform> <keyword> [limit] [--persona NAME] [--output-dir PATH] [--limit N]`
- `python main.py review-draft-batch <platform> --keywords a,b,c [--persona NAME] [--output-dir PATH] [--limit N]`
- `python main.py review-draft-batch <platform> --from-config [--persona NAME] [--output-dir PATH] [--limit N]`
- `python main.py review-history --output-dir PATH [--platform NAME] [--date YYYYMMDD] [--keyword WORD] [--limit N]`
- `python main.py review-dashboard --output-dir PATH [--platform NAME] [--date YYYYMMDD] [--keyword WORD] [--limit N]`

## `review-draft-batch` 关键词解析优先级
1. `--keywords`
2. 位置参数 `<keyword>`
3. `--from-config`（从 `config/keywords.yaml` 或 `CONFIG_DIR` 读取）

## `readonly_search` 返回值
包含：
- `plan`
- `snapshot`
- `posts`
- `parse_meta`

`parse_meta` 常用字段：
- `parser_class`
- `snapshot_mode`
- `strategy`
- `fallback_reason`
- `source_posts_count`
- `returned_count`
- `payload_hit_count`

## `manual_login_handoff` 返回值
包含：
- `plan`
- `snapshot`
- `session`
- `instructions`
- `safe_mode`
- `storage_state_exists`

## `prepare_reply_review` 返回值
包含：
- `draft`
- `review_meta`
- `snapshot`（提供 browser manager 时）
- `plan`（提供 browser manager 时）
- `safe_mode`

其中 `draft` 会带上平台特定的审核要点。

## 回复草稿导出
`review-draft` 与 `review-draft-batch` 会导出：
- 草稿正文
- `keyword`
- `parse_meta`
- `review_meta`
- `search_snapshot`
- `review_snapshot`
- `manual_notes_template`
- 平台审核要点

输出根目录还会维护：
- `history.json`
- `history.md`
- `dashboard.json`
- `dashboard.md`
- `dashboard.html`

## `doctor`
`python main.py doctor` 会报告：
- 配置目录与配置文件存在状态
- 演练模式状态
- 输出目录状态
- 浏览器请求模式 / 实际模式
- 会话状态文件数量
- AI 提供方 / 模型 / 配置状态
- 各平台启用关键词数量
- 校验警告与错误

当传入 `--json` / `--md` / `--html` 时，还会额外导出：
- `doctor.json`
- `doctor.md`
- `doctor.html`
