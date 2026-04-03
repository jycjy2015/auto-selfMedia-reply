#!/usr/bin/env python3
"""项目命令行入口。"""
import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.browser.manager import BrowserManager
from src.config.loader import get_enabled_keywords, load_config
from src.core.engine import AutoReplyEngine
from src.platforms.debug_samples import list_parser_debug_samples, run_parser_debug_samples
from src.utils.doctor import build_doctor_report, export_doctor_report, log_doctor_report
from src.utils.exporters import export_parser_sample_report, export_review_bundle, export_review_dashboard, export_review_history, export_review_manifest, export_snapshot_debug_bundle
from src.utils.logger import setup_logger


def print_usage(logger):
    """输出当前支持的命令示例。"""
    logger.info("文档：docs/README.md")
    logger.info("演示：python main.py demo")
    logger.info("人工登录接管：python main.py manual-login zhihu")
    logger.info("查看 Parser 调试样例：python main.py parser-sample list")
    logger.info("执行 Parser 调试样例：python main.py parser-sample zhihu --tag fallback --html --output-dir outputs/reviews")
    logger.info("导出只读快照调试包：python main.py snapshot-debug zhihu Python --limit 2 --output-dir outputs/reviews")
    logger.info("导出单条审核草稿：python main.py review-draft zhihu Python --persona expert --output-dir outputs/reviews --limit 1")
    logger.info("批量导出审核草稿：python main.py review-draft-batch zhihu Python --limit 2 --persona expert --output-dir outputs/reviews")
    logger.info("多关键词批量导出：python main.py review-draft-batch zhihu --keywords Python,AI --limit 1 --output-dir outputs/reviews")
    logger.info("从配置批量导出：python main.py review-draft-batch zhihu --from-config --limit 1 --output-dir outputs/reviews")
    logger.info("重建历史索引：python main.py review-history --output-dir outputs/reviews")
    logger.info("按条件重建历史索引：python main.py review-history --output-dir outputs/reviews --platform zhihu --date 20260331")
    logger.info("按关键词重建历史索引：python main.py review-history --output-dir outputs/reviews --keyword Python")
    logger.info("限制条数重建历史索引：python main.py review-history --output-dir outputs/reviews --limit 5")
    logger.info("重建仪表盘：python main.py review-dashboard --output-dir outputs/reviews")
    logger.info("项目自检：python main.py doctor --output-dir outputs/reviews [--json] [--md] [--html]")
    logger.info("完整示例：python examples/simple_demo.py")

def parse_optional_args(args, defaults):
    """解析命令行中的可选参数与位置参数。"""
    options = dict(defaults)
    positionals = []
    index = 0
    while index < len(args):
        token = args[index]
        if token == '--persona' and index + 1 < len(args):
            options['persona'] = args[index + 1]
            index += 2
            continue
        if token == '--output-dir' and index + 1 < len(args):
            options['output_dir'] = args[index + 1]
            index += 2
            continue
        if token == '--limit' and index + 1 < len(args):
            options['limit'] = int(args[index + 1])
            index += 2
            continue
        if token == '--keywords' and index + 1 < len(args):
            options['keywords'] = [part.strip() for part in args[index + 1].split(',') if part.strip()]
            index += 2
            continue
        if token == '--from-config':
            options['from_config'] = True
            index += 1
            continue
        if token == '--platform' and index + 1 < len(args):
            options['history_platform'] = args[index + 1]
            index += 2
            continue
        if token == '--date' and index + 1 < len(args):
            options['date'] = args[index + 1]
            index += 2
            continue
        if token == '--keyword' and index + 1 < len(args):
            options['history_keyword'] = args[index + 1]
            index += 2
            continue
        if token == '--history-limit' and index + 1 < len(args):
            options['history_limit'] = int(args[index + 1])
            index += 2
            continue
        if token == '--tag' and index + 1 < len(args):
            options['tag'] = args[index + 1]
            index += 2
            continue
        if token == '--category' and index + 1 < len(args):
            options['category'] = args[index + 1]
            index += 2
            continue
        if token == '--json':
            options['doctor_json'] = True
            index += 1
            continue
        if token == '--md':
            options['doctor_md'] = True
            index += 1
            continue
        if token == '--html':
            options['doctor_html'] = True
            index += 1
            continue
        positionals.append(token)
        index += 1
    return positionals, options


def build_export_payload(review: dict, parse_meta: dict, search_snapshot, review_snapshot, *, keyword: str, extra_manual_notes=None) -> dict:
    """构造审核草稿导出数据。"""
    return {
        **review["draft"],
        "keyword": keyword,
        "parse_meta": parse_meta,
        "review_meta": review.get("review_meta", {}),
        "search_snapshot": {
            "url": getattr(search_snapshot, "url", ""),
            "title": getattr(search_snapshot, "title", ""),
            "mode": getattr(search_snapshot, "mode", "unknown"),
        },
        "review_snapshot": {
            "url": getattr(review_snapshot, "url", ""),
            "title": getattr(review_snapshot, "title", ""),
            "mode": getattr(review_snapshot, "mode", "unknown"),
        },
        "manual_notes_template": extra_manual_notes or [
            "发送前检查事实准确性。",
            "按目标平台语境调整语气。",
            "再次确认账号身份与目标对象。",
        ],
    }


async def run_demo(logger):
    """运行安全示例模式。"""
    logger.info("开始运行演示模式……")
    logger.info("演示结束，详情请查看 examples/simple_demo.py。")
    return 0


async def run_doctor(logger, config: dict, engine: AutoReplyEngine, browser_manager: BrowserManager, output_dir: str | None = None, *, export_json: bool = False, export_markdown: bool = False, export_html: bool = False):
    """执行项目自检并按需导出诊断报告。"""
    report = build_doctor_report(config, browser_manager, engine.get_provider_status(), engine.get_persona_status(), output_dir=output_dir)
    log_doctor_report(logger, report)
    exported = export_doctor_report(report, report["output_dir"], export_json=export_json, export_markdown=export_markdown, export_html=export_html)
    if exported.get("json_path"):
        logger.info("自检 JSON：%s", exported["json_path"])
    if exported.get("markdown_path"):
        logger.info("自检 Markdown：%s", exported["markdown_path"])
    if exported.get("html_path"):
        logger.info("自检 HTML：%s", exported["html_path"])
    return 0


async def run_manual_login(logger, engine: AutoReplyEngine, browser_manager: BrowserManager, platform: str):
    """执行人工登录接管流程。"""
    handoff = await engine.manual_login_handoff(platform, browser_manager)
    exported_path = await handoff["session"].export_storage_state()
    await handoff["session"].close()
    logger.info("人工登录接管已就绪")
    logger.info("平台：%s", platform)
    logger.info("登录地址：%s", handoff["plan"].login_url)
    logger.info("操作说明：%s", handoff["instructions"])
    logger.info("会话状态已导出：%s", exported_path)
    return 0


async def run_review_draft(logger, engine: AutoReplyEngine, browser_manager: BrowserManager, platform: str, keyword: str, *, persona: str | None = None, output_dir: str | None = None, limit: int = 1):
    """生成单条回复审核草稿并导出。"""
    result = await engine.readonly_search(platform, keyword, browser_manager, limit=max(limit, 1))
    if not result["posts"]:
        logger.error("未找到关键词对应的帖子：%s", keyword)
        return 1
    post = result["posts"][0]
    reply = await engine.generate_reply(post, persona=persona)
    review = await engine.prepare_reply_review(post, reply, browser_manager=browser_manager, persona=persona)
    export_payload = build_export_payload(review, result.get("parse_meta", {}), result.get("snapshot"), review.get("snapshot"), keyword=keyword)
    final_output_dir = output_dir or os.getenv("OUTPUT_DIR", "outputs/reviews")
    bundle = export_review_bundle(export_payload, output_dir=final_output_dir)
    logger.info("回复审核草稿已导出")
    logger.info("平台：%s", platform)
    logger.info("关键词：%s", keyword)
    logger.info("人设：%s", persona or "default")
    logger.info("JSON：%s", bundle["json_path"])
    logger.info("Markdown：%s", bundle["markdown_path"])
    return 0


async def run_review_draft_batch(logger, engine: AutoReplyEngine, browser_manager: BrowserManager, platform: str, keywords: list[str], *, limit: int = 2, persona: str | None = None, output_dir: str | None = None):
    """批量生成审核草稿，并同步刷新 manifest/history/dashboard。"""
    final_output_dir = output_dir or os.getenv("OUTPUT_DIR", "outputs/reviews")
    if len(keywords) == 1:
        result = await engine.prepare_batch_reply_reviews(platform, keywords[0], browser_manager=browser_manager, limit=limit, persona=persona)
        items = result["items"]
        errors = []
        manifest_keywords = keywords
        parse_meta_map = {keywords[0]: result.get("parse_meta", {})}
        search_snapshot_map = {keywords[0]: result.get("search_snapshot")}
    else:
        result = await engine.prepare_multi_keyword_reply_reviews(platform, keywords, browser_manager=browser_manager, limit_per_keyword=limit, persona=persona)
        items = result["items"]
        errors = result.get("errors", [])
        manifest_keywords = result.get("keywords", keywords)
        parse_meta_map = {}
        search_snapshot_map = {}
    manifest_items = []
    for item in items:
        keyword = item.get("keyword") or keywords[0]
        item_parse_meta = parse_meta_map.get(keyword, item.get("parse_meta", {}))
        export_payload = build_export_payload(item, item_parse_meta, search_snapshot_map.get(keyword), item.get("snapshot"), keyword=keyword)
        bundle = export_review_bundle(export_payload, output_dir=final_output_dir)
        manifest_items.append({
            "keyword": keyword,
            "post_id": item["draft"]["post_id"],
            "title": item["draft"]["title"],
            "author": item["draft"].get("author", ""),
            "json_path": bundle["json_path"],
            "markdown_path": bundle["markdown_path"],
            "fallback_used": bool(item.get("fallback_used")),
            "parser_class": item_parse_meta.get("parser_class", ""),
            "snapshot_mode": item_parse_meta.get("snapshot_mode", ""),
            "strategy": item_parse_meta.get("strategy", ""),
            "fallback_reason": item_parse_meta.get("fallback_reason", ""),
            "persona": (item.get("review_meta") or {}).get("persona", ""),
            "persona_name": (item.get("review_meta") or {}).get("persona_name", ""),
        })
    manifest_path = export_review_manifest(manifest_items, output_dir=final_output_dir, platform=platform, keyword=",".join(manifest_keywords), keywords=manifest_keywords, errors=errors)
    manifest_markdown_path = str(Path(manifest_path).with_suffix(".md"))
    history_paths = export_review_history(final_output_dir)
    history_payload = json.loads(Path(history_paths["json_path"]).read_text(encoding="utf-8"))
    dashboard_paths = export_review_dashboard(final_output_dir, history_payload=history_payload)
    logger.info("批量回复审核草稿已导出")
    logger.info("平台：%s", platform)
    logger.info("关键词：%s", manifest_keywords)
    logger.info("人设：%s", persona or "default")
    logger.info("数量：%s", len(manifest_items))
    logger.info("清单 JSON：%s", manifest_path)
    logger.info("清单 Markdown：%s", manifest_markdown_path)
    logger.info("历史 JSON：%s", history_paths["json_path"])
    logger.info("历史 Markdown：%s", history_paths["markdown_path"])
    logger.info("仪表盘 JSON：%s", dashboard_paths["json_path"])
    logger.info("仪表盘 Markdown：%s", dashboard_paths["markdown_path"])
    logger.info("仪表盘 HTML：%s", dashboard_paths["html_path"])
    return 0


async def run_parser_sample(logger, platform: str | None = None, sample_name: str | None = None, *, output_dir: str | None = None, export_json: bool = False, export_markdown: bool = False, export_html: bool = False, tag: str | None = None, category: str | None = None):
    """执行 Parser 调试样例，并按需导出报告。"""
    if not platform or platform == 'list':
        samples = list_parser_debug_samples(tag=tag, category=category)
        logger.info('Parser 调试样例列表')
        logger.info('样例数量：%s', len(samples))
        logger.info('tag 筛选：%s', tag or '全部')
        logger.info('category 筛选：%s', category or '全部')
        for sample in samples:
            logger.info('[%s] %s | category=%s | tags=%s', sample.get('platform', ''), sample.get('name', ''), sample.get('category', ''), ','.join(sample.get('tags', []) or []))
        return 0

    results = run_parser_debug_samples(platform, sample_name=sample_name, tag=tag, category=category)
    if not results:
        logger.error('未找到可执行的 Parser 调试样例：%s', platform)
        return 1

    failed = 0
    logger.info('Parser 调试样例执行完成')
    for item in results:
        matched = bool(item.get('matched'))
        if not matched:
            failed += 1
        logger.info('[%s] %s', item.get('platform', ''), item.get('sample_name', ''))
        logger.info('分类：%s', item.get('category', ''))
        logger.info('Tags：%s', ','.join(item.get('tags', []) or []) or '无')
        logger.info('命中帖子数：%s', item.get('count', 0))
        logger.info('解析策略：%s', (item.get('parse_meta') or {}).get('strategy', ''))
        logger.info('校验结果：%s', '通过' if matched else '失败')
        mismatches = item.get('mismatches', []) or []
        if mismatches:
            logger.info('差异：%s', '; '.join(mismatches))
    logger.info('总样例数：%s', len(results))
    logger.info('失败数：%s', failed)

    if export_json or export_markdown or export_html:
        final_output_dir = output_dir or os.getenv('OUTPUT_DIR', 'outputs/reviews')
        exported = export_parser_sample_report(results, output_dir=final_output_dir, platform=platform, sample_name=sample_name, tag=tag, category=category, export_html=export_html)
        if export_json:
            logger.info('Parser 调试样例 JSON：%s', exported['json_path'])
        if export_markdown:
            logger.info('Parser 调试样例 Markdown：%s', exported['markdown_path'])
        if export_html and exported.get('html_path'):
            logger.info('Parser 调试样例 HTML：%s', exported['html_path'])

    return 0 if failed == 0 else 1

async def run_snapshot_debug(logger, engine: AutoReplyEngine, browser_manager: BrowserManager, platform: str, keyword: str, *, output_dir: str | None = None, limit: int = 3):
    """\u5bfc\u51fa\u53ea\u8bfb\u641c\u7d22\u5feb\u7167\u8c03\u8bd5\u5305\u3002"""
    final_output_dir = output_dir or os.getenv("OUTPUT_DIR", "outputs/reviews")
    result = await engine.readonly_search(platform, keyword, browser_manager, limit=max(limit, 1))
    bundle = export_snapshot_debug_bundle(
        platform=platform,
        keyword=keyword,
        snapshot=result.get("snapshot"),
        parse_meta=result.get("parse_meta", {}),
        posts=result.get("posts", []),
        output_dir=final_output_dir,
    )
    logger.info("\u53ea\u8bfb\u5feb\u7167\u8c03\u8bd5\u5305\u5df2\u5bfc\u51fa")
    logger.info("\u5e73\u53f0\uff1a%s", platform)
    logger.info("\u5173\u952e\u8bcd\uff1a%s", keyword)
    logger.info("\u547d\u4e2d\u5e16\u5b50\u6570\uff1a%s", len(result.get("posts", []) or []))
    logger.info("\u8c03\u8bd5\u76ee\u5f55\uff1a%s", bundle["bundle_dir"])
    logger.info("\u5feb\u7167 HTML\uff1a%s", bundle["snapshot_html_path"])
    logger.info("\u89e3\u6790\u5143\u6570\u636e\uff1a%s", bundle["parse_meta_path"])
    logger.info("\u5e16\u5b50\u5217\u8868\uff1a%s", bundle["posts_path"])
    logger.info("\u6458\u8981 Markdown\uff1a%s", bundle["summary_path"])
    return 0


async def run_review_history(logger, output_dir: str | None = None, *, platform: str | None = None, date: str | None = None, keyword: str | None = None, limit: int | None = None):
    """重建审核导出历史索引。"""
    final_output_dir = output_dir or os.getenv("OUTPUT_DIR", "outputs/reviews")
    history_paths = export_review_history(final_output_dir, platform=platform, date=date, keyword=keyword, limit=limit)
    history_payload = json.loads(Path(history_paths["json_path"]).read_text(encoding="utf-8"))
    dashboard_paths = export_review_dashboard(final_output_dir, platform=platform, date=date, keyword=keyword, limit=limit, history_payload=history_payload)
    logger.info("审核导出历史索引已重建")
    logger.info("输出目录：%s", final_output_dir)
    logger.info("平台筛选：%s", platform or "全部")
    logger.info("日期筛选：%s", date or "全部")
    logger.info("关键词筛选：%s", keyword or "全部")
    logger.info("限制数量：%s", limit if limit is not None else "全部")
    logger.info("清单数量：%s", history_payload.get("manifest_count", 0))
    logger.info("平台列表：%s", history_payload.get("platforms", []))
    logger.info("日期列表：%s", history_payload.get("dates", []))
    logger.info("历史 JSON：%s", history_paths["json_path"])
    logger.info("历史 Markdown：%s", history_paths["markdown_path"])
    logger.info("仪表盘 JSON：%s", dashboard_paths["json_path"])
    logger.info("仪表盘 Markdown：%s", dashboard_paths["markdown_path"])
    logger.info("仪表盘 HTML：%s", dashboard_paths["html_path"])
    return 0


async def run_review_dashboard(logger, output_dir: str | None = None, *, platform: str | None = None, date: str | None = None, keyword: str | None = None, limit: int | None = None):
    """重建导出仪表盘。"""
    final_output_dir = output_dir or os.getenv("OUTPUT_DIR", "outputs/reviews")
    dashboard_paths = export_review_dashboard(final_output_dir, platform=platform, date=date, keyword=keyword, limit=limit)
    dashboard_payload = json.loads(Path(dashboard_paths["json_path"]).read_text(encoding="utf-8"))
    logger.info("审核导出仪表盘已重建")
    logger.info("输出目录：%s", final_output_dir)
    logger.info("清单数量：%s", (dashboard_payload.get("summary") or {}).get("manifest_count", 0))
    logger.info("总条目数：%s", (dashboard_payload.get("summary") or {}).get("total_items", 0))
    logger.info("仪表盘 JSON：%s", dashboard_paths["json_path"])
    logger.info("仪表盘 Markdown：%s", dashboard_paths["markdown_path"])
    logger.info("仪表盘 HTML：%s", dashboard_paths["html_path"])
    return 0


async def main():
    """主程序入口，负责初始化配置、引擎与命令分发。"""
    logger = setup_logger(name="auto_reply", log_file="logs/app.log", console=True)
    logger.info("=" * 60)
    logger.info("自媒体自动回复系统")
    logger.info("=" * 60)

    try:
        config = load_config()
        logger.info("配置已加载")
    except Exception as exc:
        logger.error(f"配置加载失败：{exc}")
        return 1

    dry_run = config.get("global", {}).get("dry_run", True)
    engine = AutoReplyEngine(config, dry_run=dry_run)
    browser_manager = BrowserManager(config.get("browser", {}))

    try:
        await engine.start()
        command = sys.argv[1] if len(sys.argv) > 1 else "help"
        if command == "demo":
            return await run_demo(logger)
        if command == "doctor":
            _, options = parse_optional_args(sys.argv[2:], {"persona": None, "output_dir": None, "limit": None, "keywords": None, "from_config": False, "doctor_json": False, "doctor_md": False, "doctor_html": False})
            return await run_doctor(logger, config, engine, browser_manager, output_dir=options["output_dir"], export_json=options["doctor_json"], export_markdown=options["doctor_md"], export_html=options["doctor_html"])
        if command == "manual-login":
            if len(sys.argv) < 3:
                logger.error("用法：python main.py manual-login <platform>")
                return 1
            return await run_manual_login(logger, engine, browser_manager, sys.argv[2])
        if command == "review-draft":
            remaining, options = parse_optional_args(sys.argv[2:], {"persona": None, "output_dir": None, "limit": 1, "keywords": None, "from_config": False})
            if len(remaining) < 2:
                logger.error("用法：python main.py review-draft <platform> <keyword> [--persona NAME] [--output-dir PATH] [--limit N]")
                return 1
            return await run_review_draft(logger, engine, browser_manager, remaining[0], remaining[1], persona=options["persona"], output_dir=options["output_dir"], limit=options["limit"])
        if command == "review-draft-batch":
            remaining, options = parse_optional_args(sys.argv[2:], {"persona": None, "output_dir": None, "limit": None, "keywords": None, "from_config": False})
            if not remaining:
                logger.error("用法：python main.py review-draft-batch <platform> <keyword>|--keywords a,b|--from-config [limit] [--persona NAME] [--output-dir PATH] [--limit N]")
                return 1
            platform = remaining[0]
            keyword_list = options["keywords"] or []
            if options["from_config"]:
                keyword_list = get_enabled_keywords(config, platform)
            elif len(remaining) >= 2 and not keyword_list:
                keyword_list = [remaining[1]]
            if len(remaining) >= 3 and options["limit"] is None:
                options["limit"] = int(remaining[2])
            if not keyword_list:
                logger.error("review-draft-batch 需要提供 keyword、--keywords 或 --from-config")
                return 1
            if options["limit"] is None:
                options["limit"] = 2
            return await run_review_draft_batch(logger, engine, browser_manager, platform, keyword_list, limit=options["limit"], persona=options["persona"], output_dir=options["output_dir"])
        if command == "parser-sample":
            remaining, options = parse_optional_args(sys.argv[2:], {"persona": None, "output_dir": None, "limit": None, "keywords": None, "from_config": False, "doctor_json": False, "doctor_md": False, "doctor_html": False, "tag": None, "category": None})
            if not remaining:
                return await run_parser_sample(logger, platform='list', output_dir=options["output_dir"], export_json=options["doctor_json"], export_markdown=options["doctor_md"], export_html=options["doctor_html"], tag=options["tag"], category=options["category"])
            if remaining[0] == 'list':
                return await run_parser_sample(logger, platform='list', output_dir=options["output_dir"], export_json=options["doctor_json"], export_markdown=options["doctor_md"], export_html=options["doctor_html"], tag=options["tag"], category=options["category"])
            sample_name = remaining[1] if len(remaining) >= 2 else None
            return await run_parser_sample(logger, platform=remaining[0], sample_name=sample_name, output_dir=options["output_dir"], export_json=options["doctor_json"], export_markdown=options["doctor_md"], export_html=options["doctor_html"], tag=options["tag"], category=options["category"])
        if command == "snapshot-debug":
            remaining, options = parse_optional_args(sys.argv[2:], {"persona": None, "output_dir": None, "limit": 3, "keywords": None, "from_config": False})
            if len(remaining) < 2:
                logger.error("用法：python main.py snapshot-debug <platform> <keyword> [--output-dir PATH] [--limit N]")
                return 1
            return await run_snapshot_debug(logger, engine, browser_manager, remaining[0], remaining[1], output_dir=options["output_dir"], limit=options["limit"])
        if command == "review-history":
            _, options = parse_optional_args(sys.argv[2:], {"persona": None, "output_dir": None, "limit": None, "keywords": None, "from_config": False, "history_platform": None, "date": None, "history_keyword": None, "history_limit": None})
            history_limit = options["history_limit"] if options["history_limit"] is not None else options["limit"]
            return await run_review_history(logger, output_dir=options["output_dir"], platform=options["history_platform"], date=options["date"], keyword=options["history_keyword"], limit=history_limit)
        if command == "review-dashboard":
            _, options = parse_optional_args(sys.argv[2:], {"persona": None, "output_dir": None, "limit": None, "keywords": None, "from_config": False, "history_platform": None, "date": None, "history_keyword": None, "history_limit": None})
            dashboard_limit = options["history_limit"] if options["history_limit"] is not None else options["limit"]
            return await run_review_dashboard(logger, output_dir=options["output_dir"], platform=options["history_platform"], date=options["date"], keyword=options["history_keyword"], limit=dashboard_limit)
        print_usage(logger)
        return 0
    except KeyboardInterrupt:
        logger.info("已收到停止信号")
        return 130
    except Exception as exc:
        logger.error(f"运行时错误：{exc}", exc_info=True)
        return 1
    finally:
        await engine.stop()
        for key, value in engine.get_stats().items():
            logger.info(f"{key}: {value}")


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
