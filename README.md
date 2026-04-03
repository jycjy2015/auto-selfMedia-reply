# 自媒体安全回复开发脚手架

这是一个面向**安全开发、只读验证、人工审核**的自媒体回复脚手架项目。

当前仓库适合用于：
- 配置加载与环境隔离
- 知乎 / 小红书演练模式平台适配
- 模拟 / 真实双模式只读浏览器会话抽象
- 人工登录接管与本地会话状态复用
- 搜索快照 -> 解析器 -> 帖子数据 的只读链路
- AI 回复草稿生成与自动回退
- 只读快照调试包导出（HTML / 解析元数据 / 帖子 JSON / 摘要）
- 回复草稿、批量清单、历史索引、仪表盘导出
- 项目自检（`doctor` 命令）与静态诊断报告输出

## 当前已实现
- 知乎演练模式适配器
- 小红书演练模式适配器
- 只读会话规划与模拟 / 真实双模式抽象
- 人工登录接管流程
- 人工审核回复草稿流程
- 单条 / 批量 / 多关键词回复草稿导出
- `manifest.json` / `manifest.md` 批量清单
- `history.json` / `history.md` 历史索引
- `dashboard.json` / `dashboard.md` / `dashboard.html` 统计总览
- `doctor.json` / `doctor.md` / `doctor.html` 项目健康检查
- OpenAI / Anthropic / Ollama / 模拟提供方适配
- 只读快照调试包导出命令（`snapshot-debug`）
- 内存版调度器脚手架

## 明确未实现
- 自动化真实登录
- 自动化真实评论 / 回复发送
- 反检测、绕风控、绕平台限制逻辑

## 快速开始
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
python main.py doctor
python main.py doctor --json --md --html --output-dir outputs/reviews
python main.py manual-login zhihu
python main.py review-draft zhihu Python --persona expert --output-dir outputs/reviews --limit 1
python main.py review-draft-batch zhihu --keywords Python,AI --limit 1 --output-dir outputs/reviews
python main.py review-history --output-dir outputs/reviews
python main.py review-dashboard --output-dir outputs/reviews
python main.py snapshot-debug zhihu Python --output-dir outputs/reviews --limit 3
python main.py parser-sample list
python main.py parser-sample zhihu
python main.py parser-sample zhihu --json --md --output-dir outputs/reviews
python -m unittest discover -s tests -v
```

## 配置切换
如果你想在测试环境使用另一套配置目录，可以设置：

```bash
set CONFIG_DIR=tests\.tmp\main-cli-config
python main.py review-draft-batch zhihu --from-config --limit 1
```

### AI 人设配置
默认示例配置已经接入：

```yaml
ai:
  provider: "mock"
  persona: "default"
  persona_dir: "./config/personas"
```

- `persona`：人设标识，对应 `config/personas/<persona>.yaml`
- `persona_dir`：人设配置目录
- 内置示例：`default`（普通用户）、`expert`（偏专业分析）、`warm`（温和互动）、`concise`（简洁短评）
- 当人设文件不存在时，系统会安全回退到最小可用人设，不会中断开发流程

## 导出说明
回复草稿默认输出到：

```text
output_dir/YYYYMMDD/<platform>/
```

输出根目录还会维护：
- `history.json`
- `history.md`
- `dashboard.json`
- `dashboard.md`
- `dashboard.html`
- `doctor.json`
- `doctor.md`
- `doctor.html`

## 只读快照调试包
使用：

```bash
python main.py snapshot-debug zhihu Python --output-dir outputs/reviews --limit 3
```

会导出到：

```text
output_dir/YYYYMMDD/<platform>/snapshot-debug-<keyword>/
```

其中包含：
- `snapshot.html`
- `parse_meta.json`
- `posts.json`
- `summary.md`

适合做解析器调试、快照留档和只读抓取链路排查。

## `doctor` 自检
使用：

```bash
python main.py doctor
python main.py doctor --json --md --html --output-dir outputs/reviews
```

可以快速检查：
- 配置文件是否存在
- 演练模式是否开启
- 浏览器请求模式与实际模式
- AI 提供方是否已配置
- 已启用关键词数量
- 校验警告与错误摘要

更多文档请查看 [docs/README.md](docs/README.md)。
