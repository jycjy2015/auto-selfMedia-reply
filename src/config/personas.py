"""人设配置加载工具。"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import yaml


def resolve_persona_dir(persona_dir: Optional[str] = None) -> Path:
    """解析人设目录，未提供时默认指向项目 config/personas。"""
    if persona_dir:
        return Path(persona_dir)
    return Path(__file__).resolve().parents[2] / "config" / "personas"


def build_fallback_persona_profile(persona_name: str) -> Dict[str, Any]:
    """当找不到人设文件时返回一个最小可用的人设结构。"""
    normalized = (persona_name or "default").strip() or "default"
    return {
        "id": normalized,
        "name": normalized,
        "bio": "",
        "personality": {},
        "reply_rules": {},
        "knowledge": {},
        "language": {"expressions": []},
        "_resolved": False,
    }


def load_persona_profile(persona_name: Optional[str], persona_dir: Optional[str] = None) -> Dict[str, Any]:
    """加载指定人设；不存在时安全回退，不抛出异常。"""
    normalized = (persona_name or "default").strip() or "default"
    base_dir = resolve_persona_dir(persona_dir)
    profile = build_fallback_persona_profile(normalized)
    profile["_persona_dir"] = str(base_dir)

    file_path = base_dir / f"{normalized}.yaml"
    if not file_path.exists():
        return profile

    try:
        loaded = yaml.safe_load(file_path.read_text(encoding="utf-8")) or {}
    except Exception:
        return profile

    if not isinstance(loaded, dict):
        return profile

    expressions = loaded.get("language", {}).get("expressions", [])
    profile.update(loaded)
    profile["id"] = normalized
    profile["name"] = str(loaded.get("name") or normalized)
    profile["language"] = dict(loaded.get("language") or {})
    profile["language"]["expressions"] = [str(item) for item in expressions if str(item).strip()]
    profile["_resolved"] = True
    profile["_source_file"] = str(file_path)
    return profile
