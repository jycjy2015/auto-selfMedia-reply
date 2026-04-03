"""解析器离线调试样例库。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.browser.manager import PageSnapshot

from .registry import create_platform


def resolve_parser_sample_dir(sample_dir: Optional[str] = None) -> Path:
    """解析调试样例目录。"""
    if sample_dir:
        return Path(sample_dir)
    return Path(__file__).resolve().parents[2] / 'examples' / 'parser_samples'


def _normalize_sample_payload(path: Path) -> Dict[str, Any]:
    payload = json.loads(path.read_text(encoding='utf-8'))
    payload['name'] = str(payload.get('name') or path.stem)
    payload['platform'] = str(payload.get('platform') or path.parent.name)
    payload['path'] = str(path)
    payload['category'] = str(payload.get('category') or '').strip()
    payload['tags'] = [str(item).strip() for item in (payload.get('tags') or []) if str(item).strip()]
    return payload


def _sample_matches_filters(sample: Dict[str, Any], *, tag: Optional[str] = None, category: Optional[str] = None) -> bool:
    if tag:
        tags = [str(item).strip() for item in sample.get('tags', []) or []]
        if tag not in tags:
            return False
    if category and str(sample.get('category') or '').strip() != category:
        return False
    return True


def list_parser_debug_samples(platform: Optional[str] = None, sample_dir: Optional[str] = None, *, tag: Optional[str] = None, category: Optional[str] = None) -> List[Dict[str, Any]]:
    """列出可用的解析器调试样例。"""
    root = resolve_parser_sample_dir(sample_dir)
    if not root.exists():
        return []
    if platform:
        paths = sorted((root / platform).glob('*.json')) if (root / platform).exists() else []
    else:
        paths = sorted(root.glob('*/*.json'))
    samples = [_normalize_sample_payload(path) for path in paths]
    return [sample for sample in samples if _sample_matches_filters(sample, tag=tag, category=category)]


def load_parser_debug_sample(platform: str, sample_name: str, sample_dir: Optional[str] = None) -> Dict[str, Any]:
    """加载单个解析器调试样例。"""
    path = resolve_parser_sample_dir(sample_dir) / platform / f'{sample_name}.json'
    if not path.exists():
        raise FileNotFoundError(f'Parser debug sample not found: {platform}/{sample_name}')
    return _normalize_sample_payload(path)


def _serialize_post(post: Any) -> Dict[str, Any]:
    return {
        'platform': getattr(post, 'platform', ''),
        'post_id': getattr(post, 'post_id', ''),
        'title': getattr(post, 'title', ''),
        'content': getattr(post, 'content', ''),
        'url': getattr(post, 'url', ''),
        'author': getattr(post, 'author', ''),
        'likes': getattr(post, 'likes', 0),
        'comments': getattr(post, 'comments', 0),
    }


def _evaluate_expected(result: Dict[str, Any], expected: Dict[str, Any]) -> tuple[bool, List[str]]:
    mismatches: List[str] = []
    posts = result.get('posts', []) or []
    parse_meta = result.get('parse_meta', {}) or {}
    if 'count' in expected and result.get('count') != expected['count']:
        mismatches.append(f"count expected={expected['count']} actual={result.get('count')}")
    if 'strategy' in expected and parse_meta.get('strategy') != expected['strategy']:
        mismatches.append(f"strategy expected={expected['strategy']} actual={parse_meta.get('strategy')}")
    if 'fallback_used' in expected and bool(parse_meta.get('fallback_used')) != bool(expected['fallback_used']):
        mismatches.append(f"fallback_used expected={expected['fallback_used']} actual={parse_meta.get('fallback_used')}")
    if posts:
        first_post = posts[0]
        if 'first_post_id' in expected and first_post.get('post_id') != expected['first_post_id']:
            mismatches.append(f"first_post_id expected={expected['first_post_id']} actual={first_post.get('post_id')}")
        if 'first_title' in expected and first_post.get('title') != expected['first_title']:
            mismatches.append(f"first_title expected={expected['first_title']} actual={first_post.get('title')}")
        if 'first_author' in expected and first_post.get('author') != expected['first_author']:
            mismatches.append(f"first_author expected={expected['first_author']} actual={first_post.get('author')}")
    return len(mismatches) == 0, mismatches


def run_parser_debug_sample(platform: str, sample_name: str, sample_dir: Optional[str] = None) -> Dict[str, Any]:
    """执行单个解析器调试样例。"""
    sample = load_parser_debug_sample(platform, sample_name, sample_dir=sample_dir)
    snapshot_payload = dict(sample.get('snapshot') or {})
    snapshot = PageSnapshot(
        url=str(snapshot_payload.get('url') or ''),
        title=str(snapshot_payload.get('title') or ''),
        html=str(snapshot_payload.get('html') or ''),
        mode=str(snapshot_payload.get('mode') or 'real'),
        context_name=str(snapshot_payload.get('context_name') or f'{platform}-parser-debug'),
        status_code=int(snapshot_payload.get('status_code') or 200),
    )
    expected = dict(sample.get('expected') or {})
    adapter = create_platform(platform, config={}, dry_run=True)
    debug = adapter.parse_search_snapshot_debug(snapshot, limit=expected.get('limit'))
    posts = [_serialize_post(post) for post in debug.get('posts', []) or []]
    result = {
        'platform': platform,
        'sample_name': sample['name'],
        'sample_path': sample['path'],
        'category': sample.get('category', ''),
        'tags': list(sample.get('tags', []) or []),
        'count': len(posts),
        'posts': posts,
        'parse_meta': dict(debug.get('parse_meta') or {}),
        'expected': expected,
    }
    matched, mismatches = _evaluate_expected(result, expected)
    result['matched'] = matched
    result['mismatches'] = mismatches
    return result


def run_parser_debug_samples(platform: str, sample_name: Optional[str] = None, sample_dir: Optional[str] = None, *, tag: Optional[str] = None, category: Optional[str] = None) -> List[Dict[str, Any]]:
    """按平台执行一个或全部调试样例。"""
    if sample_name:
        return [run_parser_debug_sample(platform, sample_name, sample_dir=sample_dir)]
    samples = list_parser_debug_samples(platform=platform, sample_dir=sample_dir, tag=tag, category=category)
    return [run_parser_debug_sample(platform, item['name'], sample_dir=sample_dir) for item in samples]
