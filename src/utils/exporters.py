"""导出单条回复审核草稿。"""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Sequence


def slugify(value: str) -> str:
    text = (value or "").strip().lower()
    safe = []
    for char in text:
        if char.isalnum():
            safe.append(char)
        elif char in {'-', '_'}:
            safe.append(char)
        else:
            safe.append('-')
    normalized = ''.join(safe).strip('-')
    while '--' in normalized:
        normalized = normalized.replace('--', '-')
    return normalized or 'draft'


def _render_key_values(data: Dict[str, Any]) -> str:
    lines = []
    for key, value in data.items():
        lines.append(f"- {key}: {value}")
    return '\n'.join(lines) if lines else '- 无'


def _resolve_export_dir(output_dir: str | Path, platform: str, exported_at: datetime | None = None) -> Path:
    exported_at = exported_at or datetime.now()
    date_dir = exported_at.strftime('%Y%m%d')
    return Path(output_dir) / date_dir / slugify(platform)


def render_review_markdown(draft: Dict[str, Any]) -> str:
    checklist = '\n'.join(f"- {item}" for item in draft.get('checklist', [])) or '- 无'
    warnings = '\n'.join(f"- {item}" for item in draft.get('warnings', [])) or '- 无'
    manual_notes = '\n'.join(f"- {item}" for item in draft.get('manual_notes_template', [])) or '- 无'
    platform_points = '\n'.join(f"- {item}" for item in draft.get('platform_review_points', [])) or '- 无'
    sections = [
        "# 回复审核草稿\n\n"
        f"- 平台：{draft.get('platform', '')}\n"
        f"- 关键词：{draft.get('keyword', '')}\n"
        f"- 帖子 ID：{draft.get('post_id', '')}\n"
        f"- 作者：{draft.get('author', '')}\n"
        f"- 帖子链接：{draft.get('post_url', '')}\n"
        f"- 发送模式：{draft.get('send_mode', '')}\n\n"
        "## 标题\n\n"
        f"{draft.get('title', '')}\n\n"
        "## 建议回复\n\n"
        f"{draft.get('suggested_reply', '')}\n\n"
        "## 审核清单\n\n"
        f"{checklist}\n\n"
        "## 风险提示\n\n"
        f"{warnings}\n\n"
        "## 平台审核要点\n\n"
        f"{platform_points}\n\n"
        "## 人工备注模板\n\n"
        f"{manual_notes}\n"
    ]

    if draft.get('parse_meta'):
        sections.append("\n## 解析元数据\n\n" + _render_key_values(draft['parse_meta']) + "\n")
    if draft.get('review_meta'):
        sections.append("\n## 审核元数据\n\n" + _render_key_values(draft['review_meta']) + "\n")
    if draft.get('search_snapshot') or draft.get('review_snapshot'):
        snapshot_parts = []
        if draft.get('search_snapshot'):
            snapshot_parts.append("### 搜索快照\n\n" + _render_key_values(draft['search_snapshot']))
        if draft.get('review_snapshot'):
            snapshot_parts.append("### 审核快照\n\n" + _render_key_values(draft['review_snapshot']))
        sections.append("\n## 快照信息\n\n" + "\n\n".join(snapshot_parts) + "\n")
    return ''.join(sections)


def export_review_bundle(draft: Dict[str, Any], output_dir: str | Path = 'outputs/reviews') -> Dict[str, str]:
    """导出单条回复审核草稿。"""
    exported_at = datetime.now()
    platform_dir = _resolve_export_dir(output_dir, str(draft.get('platform', 'platform')), exported_at=exported_at)
    platform_dir.mkdir(parents=True, exist_ok=True)
    timestamp = exported_at.strftime('%Y%m%d-%H%M%S')
    platform = slugify(str(draft.get('platform', 'platform')))
    keyword = slugify(str(draft.get('keyword', 'keyword')))
    post_id = slugify(str(draft.get('post_id', 'post')))
    stem = f"{timestamp}-{platform}-{keyword}-{post_id}"
    json_path = platform_dir / f"{stem}.json"
    markdown_path = platform_dir / f"{stem}.md"

    payload = {**draft, 'exported_at': exported_at.isoformat()}
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    markdown_path.write_text(render_review_markdown(payload), encoding='utf-8')

    return {
        'json_path': str(json_path),
        'markdown_path': str(markdown_path),
    }


def _render_markdown_table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    header_line = '| ' + ' | '.join(headers) + ' |'
    separator_line = '| ' + ' | '.join('---' for _ in headers) + ' |'
    body_lines = ['| ' + ' | '.join(str(value) for value in row) + ' |' for row in rows]
    return '\n'.join([header_line, separator_line, *body_lines])


def _summarize_items_by_field(items: Sequence[Dict[str, Any]], field: str) -> Dict[str, Dict[str, int]]:
    grouped: Dict[str, Dict[str, int]] = {}
    for item in items:
        value = str(item.get(field, '') or '').strip()
        if not value:
            continue
        summary = grouped.setdefault(value, {'item_count': 0, 'fallback_count': 0, 'error_count': 0})
        summary['item_count'] += 1
        summary['fallback_count'] += 1 if item.get('fallback_used') else 0
    return grouped


def _render_group_section(title: str, key_name: str, grouped: Dict[str, Dict[str, int]]) -> str:
    if not grouped:
        return ''
    rows = [
        [key, value.get('item_count', 0), value.get('fallback_count', 0), value.get('error_count', 0)]
        for key, value in grouped.items()
    ]
    return f"\n## {title}\n\n" + _render_markdown_table([key_name, '条目数', '回退数', '错误数'], rows) + "\n"


def _collect_history_group_counts(entries: Sequence[Dict[str, Any]], field: str) -> Dict[str, Dict[str, int]]:
    grouped: Dict[str, Dict[str, int]] = {}
    for entry in entries:
        values = [str(value or '').strip() for value in entry.get(field, []) or [] if str(value or '').strip()]
        for value in set(values):
            summary = grouped.setdefault(value, {'manifest_count': 0, 'item_count': 0, 'error_count': 0})
            summary['manifest_count'] += 1
        for value in values:
            grouped[value]['item_count'] += 1
    return grouped


def render_review_manifest_markdown(payload: Dict[str, Any]) -> str:
    keywords = payload.get('keywords', []) or []
    stats = payload.get('stats', {}) or {}
    by_keyword = payload.get('by_keyword', {}) or {}
    by_parser = payload.get('by_parser', {}) or {}
    by_snapshot_mode = payload.get('by_snapshot_mode', {}) or {}
    by_strategy = payload.get('by_strategy', {}) or {}
    by_fallback_reason = payload.get('by_fallback_reason', {}) or {}
    by_persona = payload.get('by_persona', {}) or {}
    by_persona_name = payload.get('by_persona_name', {}) or {}
    items = payload.get('items', []) or []
    errors = payload.get('errors', []) or []

    sections = [
        '# \u5ba1\u6838\u5bfc\u51fa\u6e05\u5355\n\n'
        f"- \u5e73\u53f0\uff1a{payload.get('platform', '')}\n"
        f"- \u5173\u952e\u8bcd\uff1a{', '.join(str(keyword) for keyword in keywords)}\n"
        f"- \u6570\u91cf\uff1a{payload.get('count', 0)}\n"
        f"- \u5bfc\u51fa\u65f6\u95f4\uff1a{payload.get('exported_at', '')}\n\n"
        '## \u7edf\u8ba1\u4fe1\u606f\n\n'
        f"- JSON \u6587\u4ef6\u6570\uff1a{stats.get('json_file_count', 0)}\n"
        f"- Markdown \u6587\u4ef6\u6570\uff1a{stats.get('markdown_file_count', 0)}\n"
        f"- \u53bb\u91cd\u4f5c\u8005\u6570\uff1a{stats.get('unique_author_count', 0)}\n"
        f"- \u5173\u952e\u8bcd\u6570\uff1a{stats.get('keyword_count', 0)}\n"
        f"- \u56de\u9000\u6570\uff1a{stats.get('fallback_count', 0)}\n"
        f"- \u9519\u8bef\u6570\uff1a{stats.get('error_count', 0)}\n"
        f"- \u89e3\u6790\u5668\u7c7b\u578b\u6570\uff1a{stats.get('parser_class_count', 0)}\n"
        f"- \u5feb\u7167\u6a21\u5f0f\u6570\uff1a{stats.get('snapshot_mode_count', 0)}\n"
        f"- \u7b56\u7565\u6570\uff1a{stats.get('strategy_count', 0)}\n"
        f"- \u4eba\u8bbe\u6570\uff1a{stats.get('persona_count', 0)}\n"
        f"- \u4eba\u8bbe\u540d\u79f0\u6570\uff1a{stats.get('persona_name_count', 0)}\n"
    ]

    keyword_rows = [
        [keyword, summary.get('item_count', 0), summary.get('fallback_count', 0), summary.get('error_count', 0)]
        for keyword, summary in by_keyword.items()
    ]
    if keyword_rows:
        sections.append('\n## \u5173\u952e\u8bcd\u6c47\u603b\n\n' + _render_markdown_table(['\u5173\u952e\u8bcd', '\u6761\u76ee\u6570', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], keyword_rows) + '\n')
    sections.append(_render_group_section('\u89e3\u6790\u5668\u6c47\u603b', '\u89e3\u6790\u5668', by_parser))
    sections.append(_render_group_section('\u5feb\u7167\u6a21\u5f0f\u6c47\u603b', '\u5feb\u7167\u6a21\u5f0f', by_snapshot_mode))
    sections.append(_render_group_section('\u7b56\u7565\u6c47\u603b', '\u7b56\u7565', by_strategy))
    sections.append(_render_group_section('\u56de\u9000\u539f\u56e0\u6c47\u603b', '\u56de\u9000\u539f\u56e0', by_fallback_reason))
    sections.append(_render_group_section('\u4eba\u8bbe\u6c47\u603b', '\u4eba\u8bbe', by_persona))
    sections.append(_render_group_section('\u4eba\u8bbe\u540d\u79f0\u6c47\u603b', '\u4eba\u8bbe\u540d\u79f0', by_persona_name))

    if items:
        item_lines = []
        for item in items:
            item_lines.append(
                '- ' + ' | '.join([
                    f"keyword={item.get('keyword', '')}"
                    f"post_id={item.get('post_id', '')}"
                    f"author={item.get('author', '')}"
                    f"title={item.get('title', '')}"
                    f"parser={item.get('parser_class', '')}"
                    f"snapshot_mode={item.get('snapshot_mode', '')}"
                    f"strategy={item.get('strategy', '')}"
                    f"fallback_reason={item.get('fallback_reason', '')}"
                    f"persona={item.get('persona', '')}"
                    f"persona_name={item.get('persona_name', '')}"
                    f"fallback={bool(item.get('fallback_used'))}"
                    f"json={item.get('json_path', '')}"
                    f"markdown={item.get('markdown_path', '')}"
                ])
            )
        sections.append('\n## \u6761\u76ee\u5217\u8868\n\n' + '\n'.join(item_lines) + '\n')

    if errors:
        error_lines = [f"- keyword={item.get('keyword', '')} | reason={item.get('reason', '')}" for item in errors]
        sections.append('\n## \u9519\u8bef\u5217\u8868\n\n' + '\n'.join(error_lines) + '\n')

    return ''.join(part for part in sections if part)

def render_review_history_markdown(payload: Dict[str, Any]) -> str:
    sections = [
        '# \u5ba1\u6838\u5bfc\u51fa\u5386\u53f2\n\n'
        f"- \u6e05\u5355\u6570\u91cf\uff1a{payload.get('manifest_count', 0)}\n"
        f"- \u603b\u6761\u76ee\u6570\uff1a{payload.get('total_items', 0)}\n"
        f"- \u603b\u9519\u8bef\u6570\uff1a{payload.get('total_errors', 0)}\n"
        f"- \u5e73\u53f0\uff1a{', '.join(payload.get('platforms', []))}\n"
        f"- \u65e5\u671f\uff1a{', '.join(payload.get('dates', []))}\n"
        f"- \u751f\u6210\u65f6\u95f4\uff1a{payload.get('generated_at', '')}\n"
    ]

    by_platform = payload.get('by_platform', {}) or {}
    if by_platform:
        rows = [[platform, summary.get('manifest_count', 0), summary.get('item_count', 0), summary.get('error_count', 0)] for platform, summary in by_platform.items()]
        sections.append('\n## \u5e73\u53f0\u6c47\u603b\n\n' + _render_markdown_table(['\u5e73\u53f0', '\u6e05\u5355\u6570', '\u6761\u76ee\u6570', '\u9519\u8bef\u6570'], rows) + '\n')

    by_date = payload.get('by_date', {}) or {}
    if by_date:
        rows = [[date_value, summary.get('manifest_count', 0), summary.get('item_count', 0), summary.get('error_count', 0)] for date_value, summary in by_date.items()]
        sections.append('\n## \u65e5\u671f\u6c47\u603b\n\n' + _render_markdown_table(['\u65e5\u671f', '\u6e05\u5355\u6570', '\u6761\u76ee\u6570', '\u9519\u8bef\u6570'], rows) + '\n')

    for title, key_name, field in [
        ('\u89e3\u6790\u5668\u6c47\u603b', '\u89e3\u6790\u5668', 'by_parser'),
        ('\u5feb\u7167\u6a21\u5f0f\u6c47\u603b', '\u5feb\u7167\u6a21\u5f0f', 'by_snapshot_mode'),
        ('\u7b56\u7565\u6c47\u603b', '\u7b56\u7565', 'by_strategy'),
        ('\u56de\u9000\u539f\u56e0\u6c47\u603b', '\u56de\u9000\u539f\u56e0', 'by_fallback_reason'),
        ('\u4eba\u8bbe\u6c47\u603b', '\u4eba\u8bbe', 'by_persona'),
        ('\u4eba\u8bbe\u540d\u79f0\u6c47\u603b', '\u4eba\u8bbe\u540d\u79f0', 'by_persona_name'),
    ]:
        grouped = payload.get(field, {}) or {}
        if not grouped:
            continue
        rows = [[name, summary.get('manifest_count', 0), summary.get('item_count', 0), summary.get('error_count', 0)] for name, summary in grouped.items()]
        sections.append(f'\n## {title}\n\n' + _render_markdown_table([key_name, '\u6e05\u5355\u6570', '\u6761\u76ee\u6570', '\u9519\u8bef\u6570'], rows) + '\n')

    entries = payload.get('entries', []) or []
    if entries:
        rows = [[entry.get('date', ''), entry.get('platform', ''), entry.get('count', 0), ', '.join(entry.get('keywords', []) or []), ', '.join(entry.get('parser_classes', []) or []), ', '.join(entry.get('snapshot_modes', []) or []), ', '.join(entry.get('fallback_reasons', []) or []), ', '.join(entry.get('personas', []) or []), entry.get('fallback_count', 0), entry.get('error_count', 0)] for entry in entries]
        sections.append('\n## \u660e\u7ec6\u5217\u8868\n\n' + _render_markdown_table(['\u65e5\u671f', '\u5e73\u53f0', '\u6570\u91cf', '\u5173\u952e\u8bcd', '\u89e3\u6790\u5668', '\u5feb\u7167\u6a21\u5f0f', '\u56de\u9000\u539f\u56e0', '\u4eba\u8bbe', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], rows) + '\n')

    return ''.join(sections)

def _build_history_stem(platform: str | None = None, date: str | None = None, keyword: str | None = None, limit: int | None = None) -> str:
    parts = ['history']
    if platform:
        parts.append(slugify(platform))
    if date:
        parts.append(slugify(date))
    if keyword:
        parts.extend(['keyword', slugify(keyword)])
    if limit is not None:
        parts.extend(['limit', str(limit)])
    return '-'.join(parts)


def _build_dashboard_stem(platform: str | None = None, date: str | None = None, keyword: str | None = None, limit: int | None = None) -> str:
    parts = ['dashboard']
    if platform:
        parts.append(slugify(platform))
    if date:
        parts.append(slugify(date))
    if keyword:
        parts.extend(['keyword', slugify(keyword)])
    if limit is not None:
        parts.extend(['limit', str(limit)])
    return '-'.join(parts)


def _rank_grouped_stats(grouped: Dict[str, Dict[str, int]]) -> List[Dict[str, Any]]:
    ranked = [{
        'name': name,
        'item_count': values.get('item_count', 0),
        'manifest_count': values.get('manifest_count', 0),
        'fallback_count': values.get('fallback_count', 0),
        'error_count': values.get('error_count', 0),
    } for name, values in grouped.items()]
    ranked.sort(key=lambda item: (-int(item.get('item_count', 0) or 0), int(item.get('fallback_count', 0) or 0), int(item.get('error_count', 0) or 0), item.get('name', '')))
    return ranked


def _aggregate_keyword_stats_from_entries(entries: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
    grouped: Dict[str, Dict[str, int]] = {}
    for entry in entries:
        manifest_json = entry.get('manifest_json')
        if not manifest_json:
            continue
        manifest_path = Path(manifest_json)
        if not manifest_path.exists():
            continue
        payload = json.loads(manifest_path.read_text(encoding='utf-8'))
        for keyword, summary in (payload.get('by_keyword') or {}).items():
            target = grouped.setdefault(keyword, {'item_count': 0, 'fallback_count': 0, 'error_count': 0})
            target['item_count'] += int(summary.get('item_count', 0) or 0)
            target['fallback_count'] += int(summary.get('fallback_count', 0) or 0)
            target['error_count'] += int(summary.get('error_count', 0) or 0)
    return grouped


def _aggregate_manifest_group_from_entries(entries: Sequence[Dict[str, Any]], group_key: str) -> Dict[str, Dict[str, int]]:
    grouped: Dict[str, Dict[str, int]] = {}
    for entry in entries:
        manifest_json = entry.get('manifest_json')
        if not manifest_json:
            continue
        manifest_path = Path(manifest_json)
        if not manifest_path.exists():
            continue
        payload = json.loads(manifest_path.read_text(encoding='utf-8'))
        for name, summary in (payload.get(group_key) or {}).items():
            target = grouped.setdefault(name, {'item_count': 0, 'manifest_count': 0, 'fallback_count': 0, 'error_count': 0})
            target['manifest_count'] += 1
            target['item_count'] += int(summary.get('item_count', 0) or 0)
            target['fallback_count'] += int(summary.get('fallback_count', 0) or 0)
            target['error_count'] += int(summary.get('error_count', 0) or 0)
    return grouped


def build_review_dashboard_payload(history_payload: Dict[str, Any]) -> Dict[str, Any]:
    entries = list(history_payload.get('entries', []) or [])
    keyword_stats = _aggregate_keyword_stats_from_entries(entries)
    parser_stats = _aggregate_manifest_group_from_entries(entries, 'by_parser')
    snapshot_mode_stats = _aggregate_manifest_group_from_entries(entries, 'by_snapshot_mode')
    strategy_stats = _aggregate_manifest_group_from_entries(entries, 'by_strategy')
    fallback_reason_stats = _aggregate_manifest_group_from_entries(entries, 'by_fallback_reason')
    persona_stats = _aggregate_manifest_group_from_entries(entries, 'by_persona')
    persona_name_stats = _aggregate_manifest_group_from_entries(entries, 'by_persona_name')

    summary = {
        'manifest_count': int(history_payload.get('manifest_count', 0) or 0),
        'total_items': int(history_payload.get('total_items', 0) or 0),
        'total_errors': int(history_payload.get('total_errors', 0) or 0),
        'platform_count': len(history_payload.get('platforms', []) or []),
        'date_count': len(history_payload.get('dates', []) or []),
        'keyword_count': len(keyword_stats),
        'parser_count': len(parser_stats),
        'snapshot_mode_count': len(snapshot_mode_stats),
        'strategy_count': len(strategy_stats),
        'fallback_reason_count': len(fallback_reason_stats),
        'persona_count': len(persona_stats),
        'persona_name_count': len(persona_name_stats),
    }

    return {
        'summary': summary,
        'filters': dict(history_payload.get('filters', {}) or {}),
        'top_keywords': _rank_grouped_stats(keyword_stats),
        'top_parsers': _rank_grouped_stats(parser_stats),
        'top_snapshot_modes': _rank_grouped_stats(snapshot_mode_stats),
        'top_strategies': _rank_grouped_stats(strategy_stats),
        'top_fallback_reasons': _rank_grouped_stats(fallback_reason_stats),
        'top_personas': _rank_grouped_stats(persona_stats),
        'top_persona_names': _rank_grouped_stats(persona_name_stats),
        'latest_entries': entries[:10],
        'generated_at': datetime.now().isoformat(),
    }


def render_review_dashboard_markdown(payload: Dict[str, Any]) -> str:
    summary = payload.get('summary', {}) or {}
    filters = payload.get('filters', {}) or {}
    sections = [
        '# \u5ba1\u6838\u5bfc\u51fa\u4eea\u8868\u76d8\n\n'
        '## \u6982\u89c8\n\n'
        f"- \u6e05\u5355\u6570\u91cf\uff1a{summary.get('manifest_count', 0)}\n"
        f"- \u603b\u6761\u76ee\u6570\uff1a{summary.get('total_items', 0)}\n"
        f"- \u603b\u9519\u8bef\u6570\uff1a{summary.get('total_errors', 0)}\n"
        f"- \u5e73\u53f0\u6570\uff1a{summary.get('platform_count', 0)}\n"
        f"- \u65e5\u671f\u6570\uff1a{summary.get('date_count', 0)}\n"
        f"- \u5173\u952e\u8bcd\u6570\uff1a{summary.get('keyword_count', 0)}\n"
        f"- \u89e3\u6790\u5668\u6570\uff1a{summary.get('parser_count', 0)}\n"
        f"- \u56de\u9000\u539f\u56e0\u6570\uff1a{summary.get('fallback_reason_count', 0)}\n"
        f"- \u4eba\u8bbe\u6570\uff1a{summary.get('persona_count', 0)}\n"
        f"- \u4eba\u8bbe\u540d\u79f0\u6570\uff1a{summary.get('persona_name_count', 0)}\n\n"
        '## \u7b5b\u9009\u6761\u4ef6\n\n'
        f"- \u5e73\u53f0\uff1a{filters.get('platform') or '\u5168\u90e8'}\n"
        f"- \u65e5\u671f\uff1a{filters.get('date') or '\u5168\u90e8'}\n"
        f"- \u5173\u952e\u8bcd\uff1a{filters.get('keyword') or '\u5168\u90e8'}\n"
        f"- \u9650\u5236\u6570\u91cf\uff1a{filters.get('limit') if filters.get('limit') is not None else '\u5168\u90e8'}\n"
    ]

    def append_rank_section(title: str, key_name: str, items: Sequence[Dict[str, Any]]):
        if not items:
            return
        rows = [[item.get('name', ''), item.get('item_count', 0), item.get('manifest_count', 0), item.get('fallback_count', 0), item.get('error_count', 0)] for item in items]
        sections.append(f"\n## {title}\n\n" + _render_markdown_table([key_name, '\u6761\u76ee\u6570', '\u6e05\u5355\u6570', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], rows) + '\n')

    append_rank_section('\u9ad8\u9891\u5173\u952e\u8bcd', '\u5173\u952e\u8bcd', payload.get('top_keywords', []) or [])
    append_rank_section('\u9ad8\u9891\u89e3\u6790\u5668', '\u89e3\u6790\u5668', payload.get('top_parsers', []) or [])
    append_rank_section('\u9ad8\u9891\u5feb\u7167\u6a21\u5f0f', '\u5feb\u7167\u6a21\u5f0f', payload.get('top_snapshot_modes', []) or [])
    append_rank_section('\u9ad8\u9891\u7b56\u7565', '\u7b56\u7565', payload.get('top_strategies', []) or [])
    append_rank_section('\u9ad8\u9891\u56de\u9000\u539f\u56e0', '\u56de\u9000\u539f\u56e0', payload.get('top_fallback_reasons', []) or [])
    append_rank_section('\u9ad8\u9891\u4eba\u8bbe', '\u4eba\u8bbe', payload.get('top_personas', []) or [])
    append_rank_section('\u9ad8\u9891\u4eba\u8bbe\u540d\u79f0', '\u4eba\u8bbe\u540d\u79f0', payload.get('top_persona_names', []) or [])

    latest_entries = payload.get('latest_entries', []) or []
    if latest_entries:
        rows = [[entry.get('date', ''), entry.get('platform', ''), entry.get('count', 0), ', '.join(entry.get('keywords', []) or []), entry.get('fallback_count', 0), entry.get('error_count', 0)] for entry in latest_entries]
        sections.append('\n## \u6700\u65b0\u8bb0\u5f55\n\n' + _render_markdown_table(['\u65e5\u671f', '\u5e73\u53f0', '\u6570\u91cf', '\u5173\u952e\u8bcd', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], rows) + '\n')

    return ''.join(sections)

def _escape_html(value: Any) -> str:
    return html.escape(str(value if value is not None else ''))


def _render_dashboard_html_table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    header_html = ''.join(f'<th>{_escape_html(header)}</th>' for header in headers)
    body_rows = []
    for row in rows:
        cells = ''.join(f'<td>{_escape_html(value)}</td>' for value in row)
        body_rows.append(f'<tr>{cells}</tr>')
    body_html = ''.join(body_rows) if body_rows else f"<tr><td colspan='{len(headers)}'>无数据</td></tr>"
    return f'<table><thead><tr>{header_html}</tr></thead><tbody>{body_html}</tbody></table>'


def render_review_dashboard_html(payload: Dict[str, Any]) -> str:
    summary = payload.get('summary', {}) or {}
    filters = payload.get('filters', {}) or {}

    def render_rank_section(title: str, headers: Sequence[str], items: Sequence[Dict[str, Any]]) -> str:
        rows = [[item.get('name', ''), item.get('item_count', 0), item.get('manifest_count', 0), item.get('fallback_count', 0), item.get('error_count', 0)] for item in items]
        return f"<section><h2>{_escape_html(title)}</h2>{_render_dashboard_html_table(headers, rows)}</section>"

    overview_rows = [
        ['\u6e05\u5355\u6570\u91cf', summary.get('manifest_count', 0)],
        ['\u603b\u6761\u76ee\u6570', summary.get('total_items', 0)],
        ['\u603b\u9519\u8bef\u6570', summary.get('total_errors', 0)],
        ['\u5e73\u53f0\u6570', summary.get('platform_count', 0)],
        ['\u65e5\u671f\u6570', summary.get('date_count', 0)],
        ['\u5173\u952e\u8bcd\u6570', summary.get('keyword_count', 0)],
        ['\u89e3\u6790\u5668\u6570', summary.get('parser_count', 0)],
        ['\u5feb\u7167\u6a21\u5f0f\u6570', summary.get('snapshot_mode_count', 0)],
        ['\u7b56\u7565\u6570', summary.get('strategy_count', 0)],
        ['\u56de\u9000\u539f\u56e0\u6570', summary.get('fallback_reason_count', 0)],
        ['\u4eba\u8bbe\u6570', summary.get('persona_count', 0)],
        ['\u4eba\u8bbe\u540d\u79f0\u6570', summary.get('persona_name_count', 0)],
    ]
    filter_rows = [
        ['\u5e73\u53f0', filters.get('platform') or '\u5168\u90e8'],
        ['\u65e5\u671f', filters.get('date') or '\u5168\u90e8'],
        ['\u5173\u952e\u8bcd', filters.get('keyword') or '\u5168\u90e8'],
        ['\u9650\u5236\u6570\u91cf', filters.get('limit') if filters.get('limit') is not None else '\u5168\u90e8'],
    ]
    latest_rows = [[entry.get('date', ''), entry.get('platform', ''), entry.get('count', 0), ', '.join(entry.get('keywords', []) or []), entry.get('fallback_count', 0), entry.get('error_count', 0)] for entry in (payload.get('latest_entries', []) or [])]

    sections = [
        '<section><h2>\u6982\u89c8</h2>' + _render_dashboard_html_table(['\u6307\u6807', '\u503c'], overview_rows) + '</section>',
        '<section><h2>\u7b5b\u9009\u6761\u4ef6</h2>' + _render_dashboard_html_table(['\u7b5b\u9009\u9879', '\u503c'], filter_rows) + '</section>',
        render_rank_section('\u9ad8\u9891\u5173\u952e\u8bcd', ['\u5173\u952e\u8bcd', '\u6761\u76ee\u6570', '\u6e05\u5355\u6570', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], payload.get('top_keywords', []) or []),
        render_rank_section('\u9ad8\u9891\u89e3\u6790\u5668', ['\u89e3\u6790\u5668', '\u6761\u76ee\u6570', '\u6e05\u5355\u6570', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], payload.get('top_parsers', []) or []),
        render_rank_section('\u9ad8\u9891\u5feb\u7167\u6a21\u5f0f', ['\u5feb\u7167\u6a21\u5f0f', '\u6761\u76ee\u6570', '\u6e05\u5355\u6570', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], payload.get('top_snapshot_modes', []) or []),
        render_rank_section('\u9ad8\u9891\u7b56\u7565', ['\u7b56\u7565', '\u6761\u76ee\u6570', '\u6e05\u5355\u6570', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], payload.get('top_strategies', []) or []),
        render_rank_section('\u9ad8\u9891\u56de\u9000\u539f\u56e0', ['\u56de\u9000\u539f\u56e0', '\u6761\u76ee\u6570', '\u6e05\u5355\u6570', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], payload.get('top_fallback_reasons', []) or []),
        render_rank_section('\u9ad8\u9891\u4eba\u8bbe', ['\u4eba\u8bbe', '\u6761\u76ee\u6570', '\u6e05\u5355\u6570', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], payload.get('top_personas', []) or []),
        render_rank_section('\u9ad8\u9891\u4eba\u8bbe\u540d\u79f0', ['\u4eba\u8bbe\u540d\u79f0', '\u6761\u76ee\u6570', '\u6e05\u5355\u6570', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], payload.get('top_persona_names', []) or []),
        '<section><h2>\u6700\u65b0\u8bb0\u5f55</h2>' + _render_dashboard_html_table(['\u65e5\u671f', '\u5e73\u53f0', '\u6570\u91cf', '\u5173\u952e\u8bcd', '\u56de\u9000\u6570', '\u9519\u8bef\u6570'], latest_rows) + '</section>',
    ]

    return (
        '<!DOCTYPE html>'
        '<html lang="zh-CN">'
        '<head>'
        '<meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>\u5ba1\u6838\u5bfc\u51fa\u4eea\u8868\u76d8</title>'
        '<style>'
        'body{font-family:Segoe UI,Arial,sans-serif;margin:24px;background:#f6f8fb;color:#1f2937;}'
        'main{max-width:1100px;margin:0 auto;}'
        'h1,h2{margin:0 0 12px;}'
        'section{background:#fff;border:1px solid #dbe2ea;border-radius:12px;padding:16px;margin:0 0 16px;}'
        'table{width:100%;border-collapse:collapse;font-size:14px;}'
        'th,td{border:1px solid #e5e7eb;padding:8px 10px;text-align:left;vertical-align:top;}'
        'th{background:#f3f4f6;}'
        '.meta{color:#6b7280;font-size:13px;margin-bottom:16px;}'
        '</style>'
        '</head>'
        '<body>'
        '<main>'
        '<h1>\u5ba1\u6838\u5bfc\u51fa\u4eea\u8868\u76d8</h1>'
        f"<p class='meta'>\u751f\u6210\u65f6\u95f4?{_escape_html(payload.get('generated_at', ''))}</p>"
        + ''.join(sections) +
        '</main>'
        '</body>'
        '</html>'
    )

def export_review_dashboard(output_dir: str | Path, *, platform: str | None = None, date: str | None = None, keyword: str | None = None, limit: int | None = None, history_payload: Dict[str, Any] | None = None) -> Dict[str, str]:
    """导出 dashboard 统计结果。"""
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    if history_payload is None:
        history_paths = export_review_history(root, platform=platform, date=date, keyword=keyword, limit=limit)
        history_payload = json.loads(Path(history_paths['json_path']).read_text(encoding='utf-8'))
    dashboard_payload = build_review_dashboard_payload(history_payload)
    stem = _build_dashboard_stem(platform=platform, date=date, keyword=keyword, limit=limit)
    json_path = root / f'{stem}.json'
    markdown_path = root / f'{stem}.md'
    html_path = root / f'{stem}.html'
    json_path.write_text(json.dumps(dashboard_payload, ensure_ascii=False, indent=2), encoding='utf-8')
    markdown_path.write_text(render_review_dashboard_markdown(dashboard_payload), encoding='utf-8')
    html_path.write_text(render_review_dashboard_html(dashboard_payload), encoding='utf-8')
    return {'json_path': str(json_path), 'markdown_path': str(markdown_path), 'html_path': str(html_path)}


def export_review_history(output_dir: str | Path, *, platform: str | None = None, date: str | None = None, keyword: str | None = None, limit: int | None = None) -> Dict[str, str]:
    """扫描 manifest 并重建历史索引。"""
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    manifest_paths = sorted(path for path in root.glob('*/*/manifest.json') if path.is_file())

    entries = []
    for manifest_path in manifest_paths:
        payload = json.loads(manifest_path.read_text(encoding='utf-8'))
        date_value = manifest_path.parent.parent.name
        platform_value = payload.get('platform') or manifest_path.parent.name
        if platform and platform_value != platform:
            continue
        if date and date_value != date:
            continue
        keywords = list(payload.get('keywords', []) or [])
        if keyword and keyword not in keywords:
            continue
        items = list(payload.get('items', []) or [])
        parser_classes = [str(item.get('parser_class', '') or '').strip() for item in items if str(item.get('parser_class', '') or '').strip()]
        snapshot_modes = [str(item.get('snapshot_mode', '') or '').strip() for item in items if str(item.get('snapshot_mode', '') or '').strip()]
        strategies = [str(item.get('strategy', '') or '').strip() for item in items if str(item.get('strategy', '') or '').strip()]
        fallback_reasons = [str(item.get('fallback_reason', '') or '').strip() for item in items if str(item.get('fallback_reason', '') or '').strip()]
        personas = [str(item.get('persona', '') or '').strip() for item in items if str(item.get('persona', '') or '').strip()]
        persona_names = [str(item.get('persona_name', '') or '').strip() for item in items if str(item.get('persona_name', '') or '').strip()]
        entries.append({
            'date': date_value,
            'platform': platform_value,
            'count': int(payload.get('count', 0) or 0),
            'keywords': keywords,
            'fallback_count': int((payload.get('stats') or {}).get('fallback_count', 0) or 0),
            'error_count': int((payload.get('stats') or {}).get('error_count', 0) or 0),
            'parser_classes': parser_classes,
            'snapshot_modes': snapshot_modes,
            'strategies': strategies,
            'fallback_reasons': fallback_reasons,
            'personas': personas,
            'persona_names': persona_names,
            'manifest_json': str(manifest_path),
            'manifest_markdown': str(manifest_path.with_suffix('.md')),
            'exported_at': payload.get('exported_at', ''),
        })

    entries.sort(key=lambda item: (item.get('exported_at', ''), item.get('date', ''), item.get('platform', '')), reverse=True)
    if limit is not None:
        entries = entries[:max(limit, 0)]

    total_items = sum(int(item.get('count', 0) or 0) for item in entries)
    total_errors = sum(int(item.get('error_count', 0) or 0) for item in entries)
    platforms = {item.get('platform', '') for item in entries if item.get('platform')}
    dates = {item.get('date', '') for item in entries if item.get('date')}
    by_platform: Dict[str, Dict[str, int]] = {}
    by_date: Dict[str, Dict[str, int]] = {}
    for item in entries:
        platform_value = item.get('platform', '')
        date_value = item.get('date', '')
        platform_summary = by_platform.setdefault(platform_value, {'manifest_count': 0, 'item_count': 0, 'error_count': 0})
        platform_summary['manifest_count'] += 1
        platform_summary['item_count'] += int(item.get('count', 0) or 0)
        platform_summary['error_count'] += int(item.get('error_count', 0) or 0)
        date_summary = by_date.setdefault(date_value, {'manifest_count': 0, 'item_count': 0, 'error_count': 0})
        date_summary['manifest_count'] += 1
        date_summary['item_count'] += int(item.get('count', 0) or 0)
        date_summary['error_count'] += int(item.get('error_count', 0) or 0)

    history_payload = {
        'manifest_count': len(entries),
        'total_items': total_items,
        'total_errors': total_errors,
        'platforms': sorted(platforms),
        'dates': sorted(dates),
        'filters': {'platform': platform, 'date': date, 'keyword': keyword, 'limit': limit},
        'by_platform': {key: by_platform[key] for key in sorted(by_platform)},
        'by_date': {key: by_date[key] for key in sorted(by_date)},
        'by_parser': _collect_history_group_counts(entries, 'parser_classes'),
        'by_snapshot_mode': _collect_history_group_counts(entries, 'snapshot_modes'),
        'by_strategy': _collect_history_group_counts(entries, 'strategies'),
        'by_fallback_reason': _collect_history_group_counts(entries, 'fallback_reasons'),
        'by_persona': _collect_history_group_counts(entries, 'personas'),
        'by_persona_name': _collect_history_group_counts(entries, 'persona_names'),
        'entries': entries,
        'generated_at': datetime.now().isoformat(),
    }
    stem = _build_history_stem(platform=platform, date=date, keyword=keyword, limit=limit)
    json_path = root / f'{stem}.json'
    markdown_path = root / f'{stem}.md'
    json_path.write_text(json.dumps(history_payload, ensure_ascii=False, indent=2), encoding='utf-8')
    markdown_path.write_text(render_review_history_markdown(history_payload), encoding='utf-8')
    return {'json_path': str(json_path), 'markdown_path': str(markdown_path)}


def export_review_manifest(
    items: List[Dict[str, Any]],
    output_dir: str | Path,
    platform: str,
    keyword: str,
    *,
    keywords: Sequence[str] | None = None,
    errors: List[Dict[str, Any]] | None = None,
) -> str:
    exported_at = datetime.now()
    base_dir = _resolve_export_dir(output_dir, platform, exported_at=exported_at)
    base_dir.mkdir(parents=True, exist_ok=True)
    keywords = list(keywords or [value.strip() for value in keyword.split(',') if value.strip()])
    errors = list(errors or [])
    by_keyword: Dict[str, Dict[str, Any]] = {}
    for current_keyword in keywords:
        keyword_items = [item for item in items if item.get('keyword') == current_keyword]
        keyword_errors = [item for item in errors if item.get('keyword') == current_keyword]
        by_keyword[current_keyword] = {
            'item_count': len(keyword_items),
            'fallback_count': sum(1 for item in keyword_items if item.get('fallback_used')),
            'error_count': len(keyword_errors),
        }
    by_parser = _summarize_items_by_field(items, 'parser_class')
    by_snapshot_mode = _summarize_items_by_field(items, 'snapshot_mode')
    by_strategy = _summarize_items_by_field(items, 'strategy')
    by_fallback_reason = _summarize_items_by_field(items, 'fallback_reason')
    by_persona = _summarize_items_by_field(items, 'persona')
    by_persona_name = _summarize_items_by_field(items, 'persona_name')
    stats = {
        'json_file_count': sum(1 for item in items if item.get('json_path')),
        'markdown_file_count': sum(1 for item in items if item.get('markdown_path')),
        'unique_author_count': len({item.get('author', '') for item in items if item.get('author')}),
        'keyword_count': len(set(keywords)),
        'fallback_count': sum(1 for item in items if item.get('fallback_used')),
        'error_count': len(errors),
        'parser_class_count': len(by_parser),
        'snapshot_mode_count': len(by_snapshot_mode),
        'strategy_count': len(by_strategy),
        'fallback_reason_count': len(by_fallback_reason),
        'persona_count': len(by_persona),
        'persona_name_count': len(by_persona_name),
    }
    payload = {
        'platform': platform,
        'keyword': keyword,
        'keywords': keywords,
        'count': len(items),
        'stats': stats,
        'by_keyword': by_keyword,
        'by_parser': by_parser,
        'by_snapshot_mode': by_snapshot_mode,
        'by_strategy': by_strategy,
        'by_fallback_reason': by_fallback_reason,
        'by_persona': by_persona,
        'by_persona_name': by_persona_name,
        'items': items,
        'errors': errors,
        'exported_at': exported_at.isoformat(),
    }
    manifest_path = base_dir / 'manifest.json'
    manifest_markdown_path = base_dir / 'manifest.md'
    manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    manifest_markdown_path.write_text(render_review_manifest_markdown(payload), encoding='utf-8')
    return str(manifest_path)



def _normalize_snapshot_payload(snapshot: Any) -> Dict[str, Any]:
    return {
        'url': getattr(snapshot, 'url', ''),
        'title': getattr(snapshot, 'title', ''),
        'mode': getattr(snapshot, 'mode', 'unknown'),
        'context_name': getattr(snapshot, 'context_name', ''),
        'status_code': getattr(snapshot, 'status_code', 0),
    }


def _normalize_post_record(post: Any) -> Dict[str, Any]:
    if isinstance(post, dict):
        normalized = dict(post)
    else:
        normalized = {
            'platform': getattr(post, 'platform', ''),
            'post_id': getattr(post, 'post_id', ''),
            'title': getattr(post, 'title', ''),
            'content': getattr(post, 'content', ''),
            'url': getattr(post, 'url', ''),
            'author': getattr(post, 'author', ''),
            'likes': getattr(post, 'likes', 0),
            'comments': getattr(post, 'comments', 0),
            'raw_data': getattr(post, 'raw_data', {}),
        }
    created_at = normalized.get('created_at')
    if hasattr(created_at, 'isoformat'):
        normalized['created_at'] = created_at.isoformat()
    return normalized


def render_snapshot_debug_summary(payload: Dict[str, Any]) -> str:
    snapshot = payload.get('snapshot', {}) or {}
    parse_meta = payload.get('parse_meta', {}) or {}
    posts = payload.get('posts', []) or []
    post_lines = []
    for index, post in enumerate(posts, start=1):
        post_lines.append(
            f"{index}. {post.get('title', '')} | author={post.get('author', '')} | post_id={post.get('post_id', '')} | url={post.get('url', '')}"
        )
    matched_ids = ', '.join(str(item) for item in parse_meta.get('matched_post_ids', []) or []) or '\u65e0'
    post_preview = '\n'.join(f'- {line}' for line in post_lines) if post_lines else '- \u65e0'
    return (
        '# \u53ea\u8bfb\u5feb\u7167\u8c03\u8bd5\u5305\n\n'
        f"- \u5e73\u53f0\uff1a{payload.get('platform', '')}\n"
        f"- \u5173\u952e\u8bcd\uff1a{payload.get('keyword', '')}\n"
        f"- \u5bfc\u51fa\u65f6\u95f4\uff1a{payload.get('exported_at', '')}\n"
        f"- \u547d\u4e2d\u5e16\u5b50\u6570\uff1a{len(posts)}\n"
        f"- \u5feb\u7167\u6a21\u5f0f\uff1a{snapshot.get('mode', 'unknown')}\n"
        f"- \u5feb\u7167\u5730\u5740\uff1a{snapshot.get('url', '')}\n"
        f"- \u5feb\u7167\u6807\u9898\uff1a{snapshot.get('title', '')}\n"
        f"- \u89e3\u6790\u7b56\u7565\uff1a{parse_meta.get('strategy', '')}\n"
        f"- \u89e3\u6790\u5668\uff1a{parse_meta.get('parser_class', '')}\n"
        f"- \u547d\u4e2d\u5e16\u5b50 ID\uff1a{matched_ids}\n\n"
        '## \u6587\u4ef6\u8bf4\u660e\n\n'
        '- `snapshot.html`\uff1a\u641c\u7d22\u7ed3\u679c\u9875\u5feb\u7167 HTML\u3002\n'
        '- `parse_meta.json`\uff1a\u89e3\u6790\u7b56\u7565\u3001\u5339\u914d\u7ed3\u679c\u4e0e\u56de\u9000\u4fe1\u606f\u3002\n'
        '- `posts.json`\uff1a\u89e3\u6790\u51fa\u7684\u7edf\u4e00\u5e16\u5b50\u5217\u8868\u3002\n'
        '- `summary.md`\uff1a\u5f53\u524d\u8c03\u8bd5\u5305\u6458\u8981\u3002\n\n'
        '## \u5e16\u5b50\u9884\u89c8\n\n'
        f"{post_preview}\n"
    )


def export_snapshot_debug_bundle(
    *,
    platform: str,
    keyword: str,
    snapshot: Any,
    parse_meta: Dict[str, Any] | None,
    posts: Sequence[Any],
    output_dir: str | Path = 'outputs/reviews',
) -> Dict[str, str]:
    """\u5bfc\u51fa\u53ea\u8bfb\u641c\u7d22\u5feb\u7167\u8c03\u8bd5\u5305\u3002"""
    exported_at = datetime.now()
    platform_dir = _resolve_export_dir(output_dir, platform, exported_at=exported_at)
    bundle_dir = platform_dir / f"snapshot-debug-{slugify(keyword)}"
    bundle_dir.mkdir(parents=True, exist_ok=True)

    snapshot_payload = _normalize_snapshot_payload(snapshot)
    parse_payload = dict(parse_meta or {})
    post_payload = [_normalize_post_record(post) for post in posts]
    payload = {
        'platform': platform,
        'keyword': keyword,
        'snapshot': snapshot_payload,
        'parse_meta': parse_payload,
        'posts': post_payload,
        'exported_at': exported_at.isoformat(),
    }

    snapshot_html_path = bundle_dir / 'snapshot.html'
    parse_meta_path = bundle_dir / 'parse_meta.json'
    posts_path = bundle_dir / 'posts.json'
    summary_path = bundle_dir / 'summary.md'

    snapshot_html_path.write_text(getattr(snapshot, 'html', '') or '', encoding='utf-8')
    parse_meta_path.write_text(json.dumps(parse_payload, ensure_ascii=False, indent=2), encoding='utf-8')
    posts_path.write_text(json.dumps(post_payload, ensure_ascii=False, indent=2), encoding='utf-8')
    summary_path.write_text(render_snapshot_debug_summary(payload), encoding='utf-8')

    return {
        'bundle_dir': str(bundle_dir),
        'snapshot_html_path': str(snapshot_html_path),
        'parse_meta_path': str(parse_meta_path),
        'posts_path': str(posts_path),
        'summary_path': str(summary_path),
    }



def build_parser_sample_report_payload(results: Sequence[Dict[str, Any]], platform: str, sample_name: str | None = None, *, tag: str | None = None, category: str | None = None) -> Dict[str, Any]:
    """构造 Parser 调试样例报告数据。"""
    normalized_results = [dict(item) for item in results]
    sample_count = len(normalized_results)
    matched_count = sum(1 for item in normalized_results if item.get('matched'))
    failed_count = sample_count - matched_count
    fallback_sample_count = sum(1 for item in normalized_results if (item.get('parse_meta') or {}).get('fallback_used'))
    strategy_count = len({str((item.get('parse_meta') or {}).get('strategy') or '').strip() for item in normalized_results if str((item.get('parse_meta') or {}).get('strategy') or '').strip()})
    parser_class_count = len({str((item.get('parse_meta') or {}).get('parser_class') or '').strip() for item in normalized_results if str((item.get('parse_meta') or {}).get('parser_class') or '').strip()})
    total_posts = sum(int(item.get('count', 0) or 0) for item in normalized_results)
    category_count = len({str(item.get('category') or '').strip() for item in normalized_results if str(item.get('category') or '').strip()})
    tag_count = len({tag_name for item in normalized_results for tag_name in (item.get('tags') or []) if str(tag_name).strip()})
    return {
        'platform': platform,
        'sample_name': sample_name,
        'filters': {'tag': tag, 'category': category},
        'summary': {
            'sample_count': sample_count,
            'matched_count': matched_count,
            'failed_count': failed_count,
            'fallback_sample_count': fallback_sample_count,
            'strategy_count': strategy_count,
            'parser_class_count': parser_class_count,
            'category_count': category_count,
            'tag_count': tag_count,
            'total_posts': total_posts,
        },
        'results': normalized_results,
        'exported_at': datetime.now().isoformat(),
    }


def render_parser_sample_report_markdown(payload: Dict[str, Any]) -> str:
    """渲染 Parser 调试样例 Markdown 报告。"""
    summary = payload.get('summary', {}) or {}
    results = payload.get('results', []) or []
    filters = payload.get('filters', {}) or {}
    sections = [
        '# Parser 调试样例报告\n\n'
        f"- 平台：{payload.get('platform', '')}\n"
        f"- 样例：{payload.get('sample_name') or '全部'}\n"
        f"- tag 筛选：{filters.get('tag') or '全部'}\n"
        f"- category 筛选：{filters.get('category') or '全部'}\n"
        f"- 导出时间：{payload.get('exported_at', '')}\n\n"
        '## 汇总\n\n'
        f"- 样例数：{summary.get('sample_count', 0)}\n"
        f"- 通过数：{summary.get('matched_count', 0)}\n"
        f"- 失败数：{summary.get('failed_count', 0)}\n"
        f"- 回退样例数：{summary.get('fallback_sample_count', 0)}\n"
        f"- 策略种类数：{summary.get('strategy_count', 0)}\n"
        f"- 解析器种类数：{summary.get('parser_class_count', 0)}\n"
        f"- 分类数：{summary.get('category_count', 0)}\n"
        f"- Tag 数：{summary.get('tag_count', 0)}\n"
        f"- 命中帖子总数：{summary.get('total_posts', 0)}\n"
    ]
    if results:
        rows = []
        for item in results:
            parse_meta = item.get('parse_meta') or {}
            rows.append([
                item.get('sample_name', ''),
                item.get('category', ''),
                ', '.join(item.get('tags', []) or []),
                item.get('count', 0),
                parse_meta.get('strategy', ''),
                parse_meta.get('parser_class', ''),
                '是' if parse_meta.get('fallback_used') else '否',
                '通过' if item.get('matched') else '失败',
            ])
        sections.append('\n## 样例列表\n\n' + _render_markdown_table(['样例名', '分类', 'Tags', '帖子数', '策略', '解析器', '是否回退', '校验结果'], rows) + '\n')
        detail_lines = []
        for item in results:
            mismatches = '; '.join(item.get('mismatches', []) or []) or '无'
            first_post = (item.get('posts') or [{}])[0]
            detail_lines.append(
                f"- sample={item.get('sample_name', '')} | category={item.get('category', '')} | tags={','.join(item.get('tags', []) or [])} | matched={item.get('matched')} | first_post_id={first_post.get('post_id', '')} | first_title={first_post.get('title', '')} | mismatches={mismatches}"
            )
        sections.append('\n## 详细结果\n\n' + '\n'.join(detail_lines) + '\n')
    return ''.join(sections)


def render_parser_sample_report_html(payload: Dict[str, Any]) -> str:
    """渲染 Parser 调试样例 HTML 报告。"""
    summary = payload.get('summary', {}) or {}
    results = payload.get('results', []) or []
    filters = payload.get('filters', {}) or {}
    overview_rows = [
        ['平台', payload.get('platform', '')],
        ['样例', payload.get('sample_name') or '全部'],
        ['tag 筛选', filters.get('tag') or '全部'],
        ['category 筛选', filters.get('category') or '全部'],
        ['样例数', summary.get('sample_count', 0)],
        ['通过数', summary.get('matched_count', 0)],
        ['失败数', summary.get('failed_count', 0)],
        ['回退样例数', summary.get('fallback_sample_count', 0)],
        ['策略种类数', summary.get('strategy_count', 0)],
        ['解析器种类数', summary.get('parser_class_count', 0)],
        ['分类数', summary.get('category_count', 0)],
        ['Tag 数', summary.get('tag_count', 0)],
        ['命中帖子总数', summary.get('total_posts', 0)],
        ['导出时间', payload.get('exported_at', '')],
    ]
    sample_rows = []
    for item in results:
        parse_meta = item.get('parse_meta') or {}
        first_post = (item.get('posts') or [{}])[0]
        sample_rows.append([
            item.get('sample_name', ''),
            item.get('category', ''),
            ', '.join(item.get('tags', []) or []),
            item.get('count', 0),
            parse_meta.get('strategy', ''),
            parse_meta.get('parser_class', ''),
            '是' if parse_meta.get('fallback_used') else '否',
            '通过' if item.get('matched') else '失败',
            first_post.get('title', ''),
        ])
    return (
        '<!DOCTYPE html>'
        '<html lang="zh-CN">'
        '<head>'
        '<meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Parser 调试样例报告</title>'
        '<style>'
        'body{font-family:Segoe UI,Arial,sans-serif;margin:24px;background:#f6f8fb;color:#1f2937;}'
        'main{max-width:1200px;margin:0 auto;}'
        'h1,h2{margin:0 0 12px;}'
        'section{background:#fff;border:1px solid #dbe2ea;border-radius:12px;padding:16px;margin:0 0 16px;}'
        'table{width:100%;border-collapse:collapse;font-size:14px;}'
        'th,td{border:1px solid #e5e7eb;padding:8px 10px;text-align:left;vertical-align:top;}'
        'th{background:#f3f4f6;}'
        '.meta{color:#6b7280;font-size:13px;margin-bottom:16px;}'
        '</style>'
        '</head>'
        '<body>'
        '<main>'
        '<h1>Parser 调试样例报告</h1>'
        f"<p class='meta'>导出时间：{_escape_html(payload.get('exported_at', ''))}</p>"
        '<section><h2>汇总</h2>' + _render_dashboard_html_table(['字段', '值'], overview_rows) + '</section>'
        '<section><h2>样例列表</h2>' + _render_dashboard_html_table(['样例名', '分类', 'Tags', '帖子数', '策略', '解析器', '是否回退', '校验结果', '首条标题'], sample_rows) + '</section>'
        '</main>'
        '</body>'
        '</html>'
    )

def export_parser_sample_report(results: Sequence[Dict[str, Any]], output_dir: str | Path, platform: str, sample_name: str | None = None, *, tag: str | None = None, category: str | None = None, export_html: bool = False) -> Dict[str, str]:
    """导出 Parser 调试样例 JSON / Markdown / HTML 报告。"""
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    stem = f'parser-samples-{slugify(platform)}'
    if sample_name:
        stem += f'-{slugify(sample_name)}'
    if tag:
        stem += f'-tag-{slugify(tag)}'
    if category:
        stem += f'-category-{slugify(category)}'
    payload = build_parser_sample_report_payload(results, platform=platform, sample_name=sample_name, tag=tag, category=category)
    json_path = root / f'{stem}.json'
    markdown_path = root / f'{stem}.md'
    html_path = root / f'{stem}.html'
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    markdown_path.write_text(render_parser_sample_report_markdown(payload), encoding='utf-8')
    exported = {'json_path': str(json_path), 'markdown_path': str(markdown_path)}
    if export_html:
        html_path.write_text(render_parser_sample_report_html(payload), encoding='utf-8')
        exported['html_path'] = str(html_path)
    return exported
