#!/usr/bin/env python3
"""安全开发脚手架的简单演示脚本。"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.browser.manager import BrowserManager
from src.config.loader import load_config
from src.core.engine import AutoReplyEngine
from src.utils.logger import setup_logger


async def main():
    """按步骤展示项目当前支持的安全能力。"""
    logger = setup_logger('demo', console=True)
    logger.info('=' * 60)
    logger.info('自媒体自动回复系统 - 双平台安全演示')
    logger.info('=' * 60)

    logger.info('\n[1/8] 加载配置……')
    try:
        config = load_config()
        logger.info('[成功] 配置已加载')
    except Exception as exc:
        logger.error(f'[失败] 配置加载失败：{exc}')
        return

    logger.info('\n[2/8] 创建引擎与浏览器管理器……')
    engine = AutoReplyEngine(config, dry_run=True)
    browser_manager = BrowserManager(config.get('browser', {}))
    logger.info('[成功] 已在演练模式下完成初始化')

    logger.info('\n[3/8] 启动引擎……')
    await engine.start()
    logger.info('[成功] 引擎已启动')
    logger.info('AI 提供方状态：%s', engine.get_provider_status())

    logger.info('\n[4/8] 预览只读会话')
    logger.info('-' * 60)
    demo_cases = {'zhihu': ['Python'], 'xiaohongshu': ['digital']}
    for platform_name, keywords in demo_cases.items():
        plan = engine.preview_platform_session(platform_name, keywords, browser_manager)
        logger.info('平台：%s', platform_name)
        logger.info('上下文：%s', plan.context_name)
        logger.info('首页：%s', plan.home_url)
        if plan.search_urls:
            logger.info('搜索地址：%s', plan.search_urls[0])
        logger.info('会话目录：%s', plan.user_data_dir)
        logger.info('-' * 60)

    logger.info('\n[5/8] 预览人工登录接管')
    manual_plan = engine.preview_manual_login('zhihu', browser_manager)
    logger.info('人工认证上下文：%s', manual_plan.context_name)
    logger.info('登录地址：%s', manual_plan.login_url)
    logger.info('会话状态路径：%s', manual_plan.storage_state_path)
    handoff = await engine.manual_login_handoff('zhihu', browser_manager)
    logger.info('接管模式：%s', handoff['safe_mode'])
    logger.info('登录页快照模式：%s', handoff['snapshot'].mode)
    logger.info('操作说明：%s', handoff['instructions'])
    exported_state = await handoff['session'].export_storage_state()
    logger.info('导出的会话状态：%s', exported_state)
    await handoff['session'].close()

    logger.info('\n[6/8] 只读会话演示')
    for platform_name, keywords in demo_cases.items():
        plan = engine.preview_platform_session(platform_name, keywords, browser_manager)
        session = await browser_manager.create_readonly_session(plan)
        snapshot = await session.open_home()
        logger.info('%s 模式：%s', platform_name, snapshot.mode)
        logger.info('%s 地址：%s', platform_name, snapshot.url)
        await session.close()

    logger.info('\n[7/8] 搜索、生成草稿并进入人工审核')
    for platform_name, keywords in demo_cases.items():
        result = await engine.readonly_search(platform_name, keywords[0], browser_manager, limit=2)
        logger.info('平台 %s 返回 %s 条帖子', platform_name, len(result['posts']))
        logger.info('解析元数据：%s', result['parse_meta'])
        if result['posts']:
            first_post = result['posts'][0]
            reply = await engine.generate_reply(first_post)
            review = await engine.prepare_reply_review(first_post, reply, browser_manager=browser_manager)
            logger.info('标题：%s', first_post.title)
            logger.info('作者：%s', first_post.author)
            logger.info('回复草稿：%s', review['draft']['suggested_reply'])
            logger.info('审核模式：%s', review['safe_mode'])
            logger.info('审核清单：%s', review['draft']['checklist'])
            logger.info('-' * 60)

    logger.info('\n[8/8] 能力摘要')
    logger.info('  - 知乎演练模式搜索')
    logger.info('  - 小红书演练模式搜索')
    logger.info('  - 模拟 / 真实双模式只读会话抽象')
    logger.info('  - 带会话状态复用的人工登录接管')
    logger.info('  - 人工发送前的审核工作流')
    logger.info('  - 带自动回退能力的 AI 提供方适配')
    logger.info('  - 不提供真实登录自动化 / 不提供真实发送 / 不提供反检测')

    logger.info('\n统计信息：%s', engine.get_stats())
    logger.info('已注册上下文：%s', browser_manager.list_context_meta())

    await engine.stop()
    logger.info('\n演示结束')


if __name__ == '__main__':
    asyncio.run(main())
