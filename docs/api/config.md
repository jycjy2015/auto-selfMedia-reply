# 配置说明

项目运行时主要读取以下配置文件：

| 文件 | 说明 | 是否建议提供 |
|---|---|---|
| `.env` | 环境变量，例如接口密钥、代理、输出目录 | 建议 |
| `config/settings.yaml` | 全局配置、浏览器配置、AI 配置、平台配置 | 建议 |
| `config/accounts.yaml` | 账号信息与人工登录相关配置 | 可选 |
| `config/keywords.yaml` | 平台关键词配置 | 建议 |

## `.env` 常用项

```env
OPENAI_API_KEY=
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini

ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-3-5-sonnet-latest
ANTHROPIC_VERSION=2023-06-01

OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3

HTTP_PROXY=
HTTPS_PROXY=

OUTPUT_DIR=outputs/reviews
DEBUG=true
LOG_LEVEL=INFO
TZ=Asia/Shanghai
```

## `settings.yaml` 常见结构

```yaml
global:
  timezone: "Asia/Shanghai"
  locale: "zh-CN"
  dry_run: true

browser:
  type: "chromium"
  headless: false
  slow_mo: 800
  session_mode: "fake"
  allow_real_browser: false
  user_data_dir: "./browser_data"

app:
  output_dir: "./outputs/reviews"

ai:
  provider: "mock"
  model: "gpt-4o-mini"
  temperature: 0.7
  max_tokens: 500
  persona: "default"

platforms:
  zhihu:
    enabled: true
  xiaohongshu:
    enabled: true
```

## `keywords.yaml` 结构

```yaml
keywords:
  - platform: zhihu
    categories:
      - name: "AI"
        enabled: true
        words: ["Python", "AI"]
```

## `accounts.yaml` 结构

```yaml
accounts:
  - platform: zhihu
    name: "zhihu_account_1"
    enabled: true
    auth_type: "manual"
```

## 安全说明

当前仓库不会使用这些配置去做：
- 自动化真实登录
- 自动化真实评论 / 回复发送
- 反检测或绕过风控
