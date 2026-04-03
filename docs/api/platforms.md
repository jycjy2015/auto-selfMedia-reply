# 平台 API

当前仓库提供知乎与小红书的**演练模式平台适配器**，并保留了**模拟 / 真实只读会话 + 解析骨架**，方便继续开发。

## 当前已提供能力
- 使用本地样例数据进行演练模式搜索
- 支持关键词搜索
- 支持模拟回复
- 支持只读首页 URL / 搜索 URL 规划
- 支持 `ReadonlySessionPlan`
- 支持模拟 / 真实只读会话抽象
- 支持 `create_search_parser()` 解析接口
- 支持“页面快照 -> 解析器 -> 帖子列表”链路
- 支持真实 HTML 快照的结构化 JSON 提取骨架
- 未命中解析规则时自动回退到样例数据

## 常用调用方式

```python
plan = platform.plan_readonly_session(browser_manager, ["Python"])
parser = platform.create_search_parser()
session = await browser_manager.create_readonly_session(plan)
snapshot = await session.open_search("Python")
posts = parser.parse(snapshot)
```

## 真实只读模式
如果你想尝试真实浏览器只读访问：

```yaml
browser:
  session_mode: "real"
  allow_real_browser: true
```

当前版本只会尝试打开页面并提取只读页面快照，不会自动执行登录、评论或发送动作。

## 明确未实现
- 自动化真实登录
- 自动化真实评论 / 回复发送
- 反检测或绕过风控
