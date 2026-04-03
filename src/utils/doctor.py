"""项目自检辅助函数。"""
from __future__ import annotations

import html
import json
import os
from pathlib import Path
from typing import Any, Dict

from src.config.loader import get_enabled_keywords


def resolve_config_dir() -> Path:
    """解析当前应使用的配置目录。"""
    return Path(os.getenv("CONFIG_DIR") or (Path(__file__).resolve().parents[2] / "config"))


def _file_status(path: Path) -> str:
    return "found" if path.exists() else "missing"


def _resolve_output_dir(config: Dict[str, Any], explicit_output_dir: str | None = None) -> Path:
    value = explicit_output_dir or os.getenv("OUTPUT_DIR") or ((config.get("app") or {}).get("output_dir")) or "outputs/reviews"
    return Path(value)


def _build_validation(config: Dict[str, Any], report: Dict[str, Any]) -> Dict[str, Any]:
    warnings: list[str] = []
    errors: list[str] = []

    config_files = report.get("config_files") or {}
    for name, status in config_files.items():
        if status != "found":
            warnings.append(f"缺少配置文件：{name}")

    browser = report.get("browser") or {}
    requested_mode = browser.get("requested_mode") or "fake"
    effective_mode = browser.get("effective_mode") or "fake"
    if requested_mode not in {"fake", "real"}:
        errors.append(f"不支持的浏览器 session_mode：{requested_mode}")
    if requested_mode == "real" and effective_mode != "real":
        warnings.append("浏览器请求 real 模式，但已回退到 fake 模式")

    ai = report.get("ai") or {}
    if ai.get("provider") not in {"", "mock"} and not ai.get("configured", False):
        warnings.append(f"AI 提供方 {ai.get('provider')} 尚未完成配置")

    persona = report.get("persona") or {}
    if persona.get("persona") and not persona.get("resolved", False):
        warnings.append(f"AI 人设 {persona.get('persona')} 未解析，已回退到最小配置")

    platform_keywords = report.get("platform_keywords") or {}
    if not platform_keywords:
        warnings.append("配置中未找到已启用的关键词")

    platforms = config.get("platforms") or {}
    enabled_platforms = [name for name, value in platforms.items() if isinstance(value, dict) and value.get("enabled", False)]
    if not enabled_platforms:
        warnings.append("配置中未找到已启用的平台")

    return {
        "warning_count": len(warnings),
        "error_count": len(errors),
        "warnings": warnings,
        "errors": errors,
    }


def build_doctor_report(config: Dict[str, Any], browser_manager, provider_status: Dict[str, Any], persona_status: Dict[str, Any] | None = None, *, output_dir: str | None = None) -> Dict[str, Any]:
    """构建项目健康检查报告。"""
    config_dir = resolve_config_dir()
    settings_path = config_dir / "settings.yaml"
    accounts_path = config_dir / "accounts.yaml"
    keywords_path = config_dir / "keywords.yaml"
    resolved_output_dir = _resolve_output_dir(config, explicit_output_dir=output_dir)
    browser_config = config.get("browser") or {}
    state_dir = Path(browser_config.get("user_data_dir", "./browser_data")) / "states"
    state_files = sorted(path.name for path in state_dir.glob("*.json")) if state_dir.exists() else []
    platform_keywords = {}
    for platform in ("zhihu", "xiaohongshu"):
        keywords = get_enabled_keywords(config, platform)
        if keywords:
            platform_keywords[platform] = keywords

    report = {
        "config_dir": str(config_dir),
        "config_files": {
            "settings.yaml": _file_status(settings_path),
            "accounts.yaml": _file_status(accounts_path),
            "keywords.yaml": _file_status(keywords_path),
        },
        "dry_run": bool((config.get("global") or {}).get("dry_run", True)),
        "output_dir": str(resolved_output_dir),
        "output_dir_exists": resolved_output_dir.exists(),
        "browser": {
            "type": browser_config.get("type", "chromium"),
            "requested_mode": browser_config.get("session_mode", "fake"),
            "effective_mode": browser_manager.choose_session_mode(),
            "allow_real_browser": bool(browser_config.get("allow_real_browser", False)),
            "user_data_dir": str(Path(browser_config.get("user_data_dir", "./browser_data"))),
            "storage_state_count": len(state_files),
            "storage_state_files": state_files,
        },
        "ai": provider_status,
        "persona": persona_status or {},
        "platform_keywords": platform_keywords,
    }
    report["validation"] = _build_validation(config, report)
    return report


def render_doctor_markdown(report: Dict[str, Any]) -> str:
    """把 doctor 报告渲染为 Markdown。"""
    config_files = report.get("config_files") or {}
    browser = report.get("browser") or {}
    ai = report.get("ai") or {}
    persona = report.get("persona") or {}
    validation = report.get("validation") or {}

    sections = [
        "# 项目自检报告\n\n"
        f"- 配置目录：{report.get('config_dir', '')}\n"
        f"- Dry run：{report.get('dry_run', True)}\n"
        f"- 输出目录：{report.get('output_dir', '')}\n"
        f"- 输出目录是否存在：{report.get('output_dir_exists', False)}\n\n",
        "## 配置文件\n\n" + "".join(f"- {name}: {'已存在' if status == 'found' else '缺失'}\n" for name, status in config_files.items()) + "\n",
        "## 浏览器\n\n"
        f"- 类型：{browser.get('type', '')}\n"
        f"- 请求模式：{browser.get('requested_mode', '')}\n"
        f"- 实际模式：{browser.get('effective_mode', '')}\n"
        f"- 是否允许真实浏览器：{browser.get('allow_real_browser', False)}\n"
        f"- 用户数据目录：{browser.get('user_data_dir', '')}\n"
        f"- 会话状态数量：{browser.get('storage_state_count', 0)}\n\n",
        "## AI\n\n"
        f"- 提供方：{ai.get('provider', '')}\n"
        f"- 模型：{ai.get('model', '')}\n"
        f"- 是否已配置：{ai.get('configured', False)}\n"
        f"- 是否可用：{ai.get('available', False)}\n"
        f"- 原因：{ai.get('reason', '')}\n\n",
        "## 人设\n\n"
        f"- 标识：{persona.get('persona', '')}\n"
        f"- 名称：{persona.get('profile_name', '')}\n"
        f"- 是否已解析：{persona.get('resolved', False)}\n"
        f"- 人设目录：{persona.get('persona_dir', '')}\n"
        f"- 来源文件：{persona.get('source_file', '')}\n\n",
        "## 校验结果\n\n"
        f"- 警告数：{validation.get('warning_count', 0)}\n"
        f"- 错误数：{validation.get('error_count', 0)}\n",
    ]

    warnings = validation.get("warnings") or []
    errors = validation.get("errors") or []
    sections.append("\n### 警告明细\n\n" + ("\n".join(f"- {item}" for item in warnings) if warnings else "- 无") + "\n")
    sections.append("\n### 错误明细\n\n" + ("\n".join(f"- {item}" for item in errors) if errors else "- 无") + "\n")

    platform_keywords = report.get("platform_keywords") or {}
    if platform_keywords:
        sections.append("\n## 已启用关键词\n\n" + "\n".join(f"- {platform}: {len(keywords)} ({', '.join(keywords)})" for platform, keywords in platform_keywords.items()) + "\n")
    return "".join(sections)


def _escape_html(value: Any) -> str:
    return html.escape(str(value if value is not None else ""))


def _render_doctor_html_table(headers: list[str], rows: list[list[Any]]) -> str:
    head = "".join(f"<th>{_escape_html(header)}</th>" for header in headers)
    body_rows = []
    for row in rows:
        body_rows.append("<tr>" + "".join(f"<td>{_escape_html(cell)}</td>" for cell in row) + "</tr>")
    body = "".join(body_rows) if body_rows else f"<tr><td colspan='{len(headers)}'>无数据</td></tr>"
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render_doctor_html(report: Dict[str, Any]) -> str:
    """把 doctor 报告渲染为 HTML。"""
    config_files = report.get("config_files") or {}
    browser = report.get("browser") or {}
    ai = report.get("ai") or {}
    persona = report.get("persona") or {}
    validation = report.get("validation") or {}
    platform_keywords = report.get("platform_keywords") or {}

    overview_rows = [
        ["配置目录", report.get("config_dir", "")],
        ["Dry run", report.get("dry_run", True)],
        ["输出目录", report.get("output_dir", "")],
        ["输出目录是否存在", report.get("output_dir_exists", False)],
    ]
    config_rows = [[name, "已存在" if status == "found" else "缺失"] for name, status in config_files.items()]
    browser_rows = [
        ["类型", browser.get("type", "")],
        ["请求模式", browser.get("requested_mode", "")],
        ["实际模式", browser.get("effective_mode", "")],
        ["是否允许真实浏览器", browser.get("allow_real_browser", False)],
        ["用户数据目录", browser.get("user_data_dir", "")],
        ["会话状态数量", browser.get("storage_state_count", 0)],
    ]
    ai_rows = [
        ["提供方", ai.get("provider", "")],
        ["模型", ai.get("model", "")],
        ["是否已配置", ai.get("configured", False)],
        ["是否可用", ai.get("available", False)],
        ["原因", ai.get("reason", "")],
    ]
    persona_rows = [
        ["标识", persona.get("persona", "")],
        ["名称", persona.get("profile_name", "")],
        ["是否已解析", persona.get("resolved", False)],
        ["人设目录", persona.get("persona_dir", "")],
        ["来源文件", persona.get("source_file", "")],
    ]
    validation_rows = [
        ["警告数", validation.get("warning_count", 0)],
        ["错误数", validation.get("error_count", 0)],
    ]
    warning_rows = [[item] for item in (validation.get("warnings") or [])]
    error_rows = [[item] for item in (validation.get("errors") or [])]
    keyword_rows = [[platform, len(keywords), ", ".join(keywords)] for platform, keywords in platform_keywords.items()]

    sections = [
        "<section><h2>概览</h2>" + _render_doctor_html_table(["项目", "值"], overview_rows) + "</section>",
        "<section><h2>配置文件</h2>" + _render_doctor_html_table(["文件", "状态"], config_rows) + "</section>",
        "<section><h2>浏览器</h2>" + _render_doctor_html_table(["项目", "值"], browser_rows) + "</section>",
        "<section><h2>AI</h2>" + _render_doctor_html_table(["项目", "值"], ai_rows) + "</section>",
        "<section><h2>人设</h2>" + _render_doctor_html_table(["项目", "值"], persona_rows) + "</section>",
        "<section><h2>校验结果</h2>" + _render_doctor_html_table(["项目", "值"], validation_rows) + "</section>",
        "<section><h2>警告明细</h2>" + _render_doctor_html_table(["警告"], warning_rows) + "</section>",
        "<section><h2>错误明细</h2>" + _render_doctor_html_table(["错误"], error_rows) + "</section>",
    ]
    if keyword_rows:
        sections.append("<section><h2>已启用关键词</h2>" + _render_doctor_html_table(["平台", "数量", "关键词"], keyword_rows) + "</section>")

    return (
        "<!DOCTYPE html>"
        "<html lang=\"zh-CN\">"
        "<head>"
        "<meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>项目自检报告</title>"
        "<style>"
        "body{font-family:Segoe UI,Arial,sans-serif;margin:24px;background:#f6f8fb;color:#1f2937;}"
        "main{max-width:1100px;margin:0 auto;}"
        "section{background:#fff;border:1px solid #dbe2ea;border-radius:12px;padding:16px;margin:0 0 16px;}"
        "h1,h2{margin:0 0 12px;}"
        "table{width:100%;border-collapse:collapse;font-size:14px;}"
        "th,td{border:1px solid #e5e7eb;padding:8px 10px;text-align:left;vertical-align:top;}"
        "th{background:#f3f4f6;}"
        "</style>"
        "</head>"
        "<body><main><h1>项目自检报告</h1>" + "".join(sections) + "</main></body></html>"
    )


def export_doctor_report(report: Dict[str, Any], output_dir: str | Path, *, export_json: bool = False, export_markdown: bool = False, export_html: bool = False) -> Dict[str, str]:
    """按需导出 doctor 报告到 JSON / Markdown / HTML。"""
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    paths: Dict[str, str] = {}
    if export_json:
        json_path = root / "doctor.json"
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        paths["json_path"] = str(json_path)
    if export_markdown:
        markdown_path = root / "doctor.md"
        markdown_path.write_text(render_doctor_markdown(report), encoding="utf-8")
        paths["markdown_path"] = str(markdown_path)
    if export_html:
        html_path = root / "doctor.html"
        html_path.write_text(render_doctor_html(report), encoding="utf-8")
        paths["html_path"] = str(html_path)
    return paths


def log_doctor_report(logger, report: Dict[str, Any]) -> None:
    logger.info("项目自检报告")
    logger.info("配置目录：%s", report.get("config_dir", ""))
    for name, status in (report.get("config_files") or {}).items():
        logger.info("%s：%s", name, "已存在" if status == "found" else "缺失")
    logger.info("Dry run：%s", report.get("dry_run", True))
    logger.info("输出目录：%s", report.get("output_dir", ""))
    logger.info("输出目录是否存在：%s", report.get("output_dir_exists", False))

    browser = report.get("browser") or {}
    logger.info("浏览器类型：%s", browser.get("type", ""))
    logger.info("浏览器请求模式：%s", browser.get("requested_mode", ""))
    logger.info("浏览器实际模式：%s", browser.get("effective_mode", ""))
    logger.info("是否允许真实浏览器：%s", browser.get("allow_real_browser", False))
    logger.info("浏览器用户数据目录：%s", browser.get("user_data_dir", ""))
    logger.info("会话状态数量：%s", browser.get("storage_state_count", 0))

    ai = report.get("ai") or {}
    logger.info("AI 提供方：%s", ai.get("provider", ""))
    logger.info("AI 模型：%s", ai.get("model", ""))
    logger.info("AI 是否已配置：%s", ai.get("configured", False))
    logger.info("AI 是否可用：%s", ai.get("available", False))
    logger.info("AI 原因：%s", ai.get("reason", ""))

    persona = report.get("persona") or {}
    logger.info("AI 人设：%s", persona.get("persona", ""))
    logger.info("AI 人设名称：%s", persona.get("profile_name", ""))
    logger.info("AI 人设已解析：%s", persona.get("resolved", False))
    logger.info("AI 人设目录：%s", persona.get("persona_dir", ""))
    logger.info("AI 人设来源文件：%s", persona.get("source_file", ""))

    validation = report.get("validation") or {}
    logger.info("校验警告数：%s", validation.get("warning_count", 0))
    logger.info("校验错误数：%s", validation.get("error_count", 0))
    for item in validation.get("warnings", []) or []:
        logger.info("警告：%s", item)
    for item in validation.get("errors", []) or []:
        logger.info("错误：%s", item)

    for platform, keywords in (report.get("platform_keywords") or {}).items():
        logger.info("已启用关键词 [%s]：%s", platform, len(keywords))
