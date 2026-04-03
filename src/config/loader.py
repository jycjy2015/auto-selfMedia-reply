"""配置加载器。"""
import os
from pathlib import Path
from typing import Any, Dict, List

import yaml
from dotenv import load_dotenv

_config: Dict[str, Any] | None = None


def load_config(config_dir: str = None) -> Dict[str, Any]:
    """加载 settings / accounts / keywords，并与环境变量合并。"""
    global _config
    if _config is not None:
        return _config

    load_dotenv()
    if config_dir is None:
        config_dir = os.getenv('CONFIG_DIR') or (Path(__file__).parent.parent.parent / "config")

    config: Dict[str, Any] = {}
    settings_file = Path(config_dir) / "settings.yaml"
    if settings_file.exists():
        config.update(yaml.safe_load(settings_file.read_text(encoding="utf-8")) or {})

    accounts_file = Path(config_dir) / "accounts.yaml"
    if accounts_file.exists():
        config["accounts"] = (yaml.safe_load(accounts_file.read_text(encoding="utf-8")) or {}).get("accounts", [])

    keywords_file = Path(config_dir) / "keywords.yaml"
    if keywords_file.exists():
        config["keywords"] = (yaml.safe_load(keywords_file.read_text(encoding="utf-8")) or {}).get("keywords", [])

    _merge_env_config(config)
    _config = config
    return config


def _merge_env_config(config: Dict[str, Any]):
    """把环境变量中的 provider 与代理配置合并到内存配置。"""
    config.setdefault("ai", {})
    if os.getenv("OPENAI_API_KEY"):
        config["ai"]["openai_api_key"] = os.getenv("OPENAI_API_KEY")
        config["ai"].setdefault("provider", "openai")
        if os.getenv("OPENAI_BASE_URL"):
            config["ai"]["openai_base_url"] = os.getenv("OPENAI_BASE_URL")
        if os.getenv("OPENAI_MODEL"):
            config["ai"]["model"] = os.getenv("OPENAI_MODEL")
    if os.getenv("ANTHROPIC_API_KEY"):
        config["ai"]["anthropic_api_key"] = os.getenv("ANTHROPIC_API_KEY")
        config["ai"].setdefault("provider", "anthropic")
        if os.getenv("ANTHROPIC_MODEL"):
            config["ai"]["model"] = os.getenv("ANTHROPIC_MODEL")
        if os.getenv("ANTHROPIC_VERSION"):
            config["ai"]["anthropic_version"] = os.getenv("ANTHROPIC_VERSION")
    if os.getenv("OLLAMA_BASE_URL"):
        config["ai"]["ollama_base_url"] = os.getenv("OLLAMA_BASE_URL")
        config["ai"].setdefault("provider", "ollama")
        if os.getenv("OLLAMA_MODEL"):
            config["ai"]["model"] = os.getenv("OLLAMA_MODEL")
    if not config["ai"]:
        config.pop("ai")

    if os.getenv("HTTP_PROXY") or os.getenv("HTTPS_PROXY"):
        browser = config.setdefault("browser", {})
        proxy = browser.setdefault("proxy", {})
        if os.getenv("HTTP_PROXY"):
            proxy["server"] = os.getenv("HTTP_PROXY")


def get_enabled_keywords(config: Dict[str, Any], platform: str) -> List[str]:
    """提取某个平台当前启用的关键词列表。"""
    keywords: List[str] = []
    for platform_block in config.get('keywords', []):
        if platform_block.get('platform') != platform:
            continue
        for category in platform_block.get('categories', []):
            if not category.get('enabled', False):
                continue
            for word in category.get('words', []):
                text = str(word).strip()
                if text and text not in keywords:
                    keywords.append(text)
    return keywords


def get_config() -> Dict[str, Any]:
    """获取已缓存的配置对象。"""
    return load_config() if _config is None else _config
