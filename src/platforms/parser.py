"""只读页面解析接口与真实 HTML 解析骨架。"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Iterator, List, Optional

from .base import Post


@dataclass
class SearchResultParser:
    """搜索结果解析器基类。"""

    platform: str
    fixtures: Iterable[dict]
    last_parse_meta: Dict[str, Any] = field(default_factory=dict)

    def parse(self, snapshot) -> List[Post]:
        """优先解析真实快照，失败时回退到样例数据。"""
        fixture_items = list(self.fixtures)
        snapshot_mode = getattr(snapshot, "mode", "unknown")
        if snapshot_mode == "real":
            real_posts, meta = self._parse_real_snapshot(snapshot)
            if real_posts:
                self.last_parse_meta = meta
                return real_posts
            self.last_parse_meta = {
                **meta,
                "strategy": "fixtures_fallback",
                "fallback_used": True,
            }
            return self._build_posts_from_items(fixture_items, snapshot)

        self.last_parse_meta = {
            "strategy": "fixtures",
            "fallback_used": False,
            "fallback_reason": None,
            "parser_class": self.__class__.__name__,
            "platform": self.platform,
            "snapshot_mode": snapshot_mode,
            "payloads_count": 0,
            "payload_hit_count": 0,
            "candidates_count": 0,
            "matched_count": len(fixture_items),
        }
        return self._build_posts_from_items(fixture_items, snapshot)

    def _parse_real_snapshot(self, snapshot) -> tuple[List[Post], Dict[str, Any]]:
        """尝试从真实页面快照中的结构化数据提取帖子。"""
        html = getattr(snapshot, "html", "") or ""
        payloads = self._extract_json_payloads(html)
        normalized_items: List[Dict[str, Any]] = []
        seen = set()
        candidates_count = 0
        payload_hit_count = 0

        for payload in payloads:
            payload_matched = False
            for candidate in self._walk_candidates(payload):
                candidates_count += 1
                item = self._normalize_candidate(candidate)
                if not item:
                    continue
                unique_key = item.get("post_id") or item.get("url") or item.get("title")
                if not unique_key or unique_key in seen:
                    continue
                seen.add(unique_key)
                normalized_items.append(item)
                payload_matched = True
            if payload_matched:
                payload_hit_count += 1

        posts = self._build_posts_from_items(normalized_items, snapshot)
        fallback_reason = None
        if not posts:
            fallback_reason = "no_json_payloads" if not payloads else "no_supported_items"

        return posts, {
            "strategy": "real_snapshot",
            "fallback_used": False,
            "fallback_reason": fallback_reason,
            "parser_class": self.__class__.__name__,
            "platform": self.platform,
            "snapshot_mode": getattr(snapshot, "mode", "unknown"),
            "payloads_count": len(payloads),
            "payload_hit_count": payload_hit_count,
            "candidates_count": candidates_count,
            "matched_count": len(posts),
        }

    def _extract_json_payloads(self, html: str) -> List[Any]:
        """从 HTML 中提取常见脚本变量里的 JSON 数据。"""
        payloads: List[Any] = []
        patterns = [
            r'<script[^>]*type=["\']application/json["\'][^>]*>(.*?)</script>',
            r'window\.__INITIAL_STATE__\s*=\s*(\{.*?\})\s*;',
            r'window\.__INITIAL_SSR_STATE__\s*=\s*(\{.*?\})\s*;',
            r'window\.__NEXT_DATA__\s*=\s*(\{.*?\})\s*;',
            r'window\.__NUXT__\s*=\s*(\{.*?\})\s*;',
            r'window\.__APOLLO_STATE__\s*=\s*(\{.*?\})\s*;',
        ]
        for pattern in patterns:
            for block in re.findall(pattern, html, flags=re.IGNORECASE | re.DOTALL):
                text = (block or "").strip()
                if not text:
                    continue
                try:
                    payloads.append(json.loads(text))
                except json.JSONDecodeError:
                    continue
        return payloads

    def _walk_candidates(self, value: Any) -> Iterator[Dict[str, Any]]:
        if isinstance(value, dict):
            yield value
            for nested in value.values():
                yield from self._walk_candidates(nested)
        elif isinstance(value, list):
            for item in value:
                yield from self._walk_candidates(item)

    def _normalize_candidate(self, candidate: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """子类负责把平台原始结构标准化为统一字段。"""
        return None

    def _build_posts_from_items(self, items: Iterable[dict], snapshot) -> List[Post]:
        return [
            Post(
                platform=self.platform,
                post_id=str(item.get("post_id") or item.get("id") or item.get("url") or item.get("title") or "unknown"),
                title=item.get("title", ""),
                content=item.get("content", ""),
                url=item.get("url", ""),
                author=item.get("author", ""),
                likes=self._to_int(item.get("likes", 0)),
                comments=self._to_int(item.get("comments", 0)),
                raw_data={
                    "tags": item.get("tags", []),
                    "source_mode": getattr(snapshot, "mode", "unknown"),
                    "source_url": getattr(snapshot, "url", ""),
                    "snapshot_title": getattr(snapshot, "title", ""),
                },
            )
            for item in items
        ]

    def _to_int(self, value: Any) -> int:
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, (int, float)):
            return int(value)
        if isinstance(value, str):
            digits = re.sub(r"[^0-9]", "", value)
            return int(digits) if digits else 0
        return 0

    def _pick_nested(self, data: Dict[str, Any], *paths: str, default: str = "") -> str:
        for path in paths:
            current: Any = data
            ok = True
            for key in path.split("."):
                if not isinstance(current, dict) or key not in current:
                    ok = False
                    break
                current = current[key]
            if ok and current not in (None, ""):
                return str(current)
        return default


class ZhihuSearchResultParser(SearchResultParser):
    """知乎搜索结果解析器。"""

    def _normalize_candidate(self, candidate: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        title = self._pick_nested(candidate, "title", "headline", "name", "target.titleArea.text", "target.titleArea.title", "target.question.title")
        content = self._pick_nested(candidate, "excerpt", "content", "description", "target.excerptArea.text", "target.excerptArea.richText", "target.content")
        url = self._pick_nested(candidate, "url", "target.url", "target.link.url", "target.shareLink")
        post_id = self._pick_nested(candidate, "id", "object_id", "token", "target.id")
        author = self._pick_nested(candidate, "author.name", "authorName", "target.author.name")
        likes = candidate.get("voteup_count") or candidate.get("likes") or self._pick_nested(candidate, "target.metrics.voteupCount", "target.voteupCount", default="0")
        comments = candidate.get("comment_count") or candidate.get("answer_count") or self._pick_nested(candidate, "target.metrics.commentCount", "target.commentCount", default="0")
        if not title or (not content and not url):
            return None
        return {
            "post_id": post_id or url or title,
            "title": title,
            "content": content,
            "url": url,
            "author": author,
            "likes": likes,
            "comments": comments,
            "tags": [],
        }


class XiaohongshuSearchResultParser(SearchResultParser):
    """小红书搜索结果解析器。"""

    def _normalize_candidate(self, candidate: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        title = self._pick_nested(candidate, "displayTitle", "title", "noteCard.displayTitle", "note_card.display_title", "note_card.title")
        content = self._pick_nested(candidate, "desc", "content", "noteCard.desc", "note_card.desc")
        url = self._pick_nested(candidate, "url", "noteCard.url", "noteCard.shareLink", "note_card.share_info.link", "note_card.share_link")
        post_id = self._pick_nested(candidate, "noteId", "id", "note_id", "noteCard.noteId", "note_card.note_id")
        author = self._pick_nested(candidate, "user.nickname", "user.nick_name", "author.nickname", "author.name", "noteCard.user.nickname", "note_card.user.nickname", "note_card.user.nick_name")
        likes = self._pick_nested(candidate, "interaction.likedCount", "likedCount", "noteCard.interactInfo.likedCount", "note_card.interact_info.liked_count", default="0")
        comments = self._pick_nested(candidate, "interaction.commentCount", "commentCount", "noteCard.interactInfo.commentCount", "note_card.interact_info.comment_count", default="0")
        if not title or (not content and not url):
            return None
        return {
            "post_id": post_id or url or title,
            "title": title,
            "content": content,
            "url": url,
            "author": author,
            "likes": likes,
            "comments": comments,
            "tags": [],
        }
