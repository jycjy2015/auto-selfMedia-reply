# 快速开始

> 当前仓库的目标是先打通 **配置 + 双平台演练模式 + 浏览器只读会话 + AI 提供方 + 解析骨架 + 导出/诊断能力**，再继续扩展业务层能力。

## 前置条件
先完成 [环境配置](./environment.md)。

## 推荐命令

```bash
python examples/config_template.py
python examples/simple_demo.py
python main.py demo
python main.py doctor
python main.py doctor --json --md --html --output-dir outputs/reviews
python main.py manual-login zhihu
python main.py review-draft zhihu Python --persona expert --output-dir outputs/reviews --limit 1
python main.py review-draft-batch zhihu --keywords Python,AI --limit 1 --output-dir outputs/reviews
python main.py review-draft-batch zhihu --from-config --limit 1 --output-dir outputs/reviews
python main.py review-history --output-dir outputs/reviews
python main.py review-dashboard --output-dir outputs/reviews
python -m unittest discover -s tests -v
```

## 当前示例覆盖
1. 双平台只读会话规划
2. 真实 / 模拟只读会话抽象
3. 搜索 URL 预览
4. `页面快照 -> 解析器 -> 帖子列表` 只读链路
5. 真实 HTML 快照解析骨架
6. AI 提供方适配与自动回退
7. 人工登录接管与会话状态导出
8. 审核草稿与统计导出
9. `doctor` 项目自检与 HTML 诊断页

## 从配置读取关键词
`review-draft-batch` 支持直接读取 `config/keywords.yaml` 中当前平台启用的关键词：

```bash
python main.py review-draft-batch zhihu --from-config --limit 1 --output-dir outputs/reviews
```

如果你想切换到另一套配置目录，可以设置环境变量：

```bash
set CONFIG_DIR=tests\.tmp\main-cli-config
python main.py review-draft-batch zhihu --from-config --limit 1
```

## 导出目录结构

```text
outputs/reviews/YYYYMMDD/<platform>/
```

批量模式会在输出目录中补充：
- `manifest.json` / `manifest.md`
- `history.json` / `history.md`
- `dashboard.json` / `dashboard.md` / `dashboard.html`
- `doctor.json` / `doctor.md` / `doctor.html`

## 如果要尝试真实只读浏览器
在 `config/settings.yaml` 中设置：

```yaml
browser:
  session_mode: "real"
  allow_real_browser: true
```

> 这里只是打开真实页面并提取只读快照，不包含真实登录、真实评论发送或反检测逻辑。

## 安全边界
当前版本不会帮你：
- 自动化真实登录
- 自动化真实评论 / 回复发送
- 实现反检测或绕过平台风控
