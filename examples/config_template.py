#!/usr/bin/env python3
"""配置系统示例脚本。"""

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config.loader import get_config, load_config


def _read_nested(config: dict[str, Any], dotted_key: str, default: Any = None) -> Any:
    """按 a.b.c 形式读取嵌套配置。"""
    current: Any = config
    for part in dotted_key.split('.'):
        if not isinstance(current, dict):
            return default
        current = current.get(part)
        if current is None:
            return default
    return current


def demo_config():
    """演示如何读取项目配置。"""
    print('=' * 60)
    print('配置系统演示')
    print('=' * 60)

    config = load_config()
    cached_config = get_config()

    print('\n1. 全局配置：')
    global_config = config.get('global', {})
    print(f"   时区：{global_config.get('timezone')}")
    print(f"   语言：{global_config.get('locale')}")
    print(f"   测试模式：{global_config.get('dry_run')}")

    print('\n2. 浏览器配置：')
    browser_config = config.get('browser', {})
    print(f"   浏览器类型：{browser_config.get('type')}")
    print(f"   无头模式：{browser_config.get('headless')}")
    print(f"   视口：{browser_config.get('viewport')}")

    print('\n3. AI 配置：')
    ai_config = config.get('ai', {})
    print(f"   提供方：{ai_config.get('provider')}")
    print(f"   模型：{ai_config.get('model')}")
    print(f"   温度：{ai_config.get('temperature')}")

    print('\n4. 平台配置：')
    platforms_config = config.get('platforms', {})
    for name, platform in platforms_config.items():
        print(f"   - {name}: 是否启用={platform.get('enabled')}")

    print('\n5. 账号配置：')
    accounts = config.get('accounts', [])
    for account in accounts:
        print(f"   - {account.get('name')}: {account.get('platform')}")

    print('\n6. 关键词配置：')
    keywords = config.get('keywords', [])
    for kw_config in keywords:
        platform = kw_config.get('platform')
        categories = kw_config.get('categories', [])
        print(f"   {platform}：")
        for cat in categories:
            if cat.get('enabled'):
                words = cat.get('words', [])
                print(f"     - {cat.get('name')}: {len(words)} 个关键词")

    print('\n7. 单项读取示例：')
    print(f"   AI 提供方：{_read_nested(cached_config, 'ai.provider')}")
    print(f"   输出目录：{_read_nested(cached_config, 'app.output_dir')}")

    print('\n' + '=' * 60)
    print('提示：请复制 config/*.yaml.example 为 config/*.yaml')
    print('      并根据需要修改实际配置。')
    print('=' * 60)


if __name__ == '__main__':
    demo_config()
