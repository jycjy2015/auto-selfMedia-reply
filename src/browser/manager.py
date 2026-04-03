"""安全浏览器会话管理器，支持 fake / real 只读模式。"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

logger = logging.getLogger(__name__)


@dataclass
class PageSnapshot:
    url: str
    title: str
    html: str
    mode: str
    context_name: str
    status_code: int = 200


class FakeReadonlySession:
    """基于本地假会话的只读访问实现。"""
    def __init__(self, plan):
        self.plan = plan
        self.mode = "fake"

    async def open_url(self, url: str) -> PageSnapshot:
        return PageSnapshot(url=url, title=f"fake:{self.plan.platform}", html=f"<html data-platform='{self.plan.platform}' data-mode='fake'></html>", mode=self.mode, context_name=self.plan.context_name, status_code=200)

    async def open_home(self) -> PageSnapshot:
        return await self.open_url(self.plan.home_url)

    async def open_search(self, keyword: str) -> PageSnapshot:
        for candidate in self.plan.search_urls:
            if keyword and keyword in candidate:
                return await self.open_url(candidate)
        return await self.open_url(self.plan.search_urls[0] if self.plan.search_urls else self.plan.home_url)

    async def close(self):
        return None


class RealReadonlySession:
    """基于 Playwright 的真实只读会话实现。"""
    def __init__(self, manager, plan):
        self.manager = manager
        self.plan = plan
        self.mode = "real"

    async def open_url(self, url: str) -> PageSnapshot:
        context = await self.manager.ensure_context(
            self.plan.context_name,
            user_data_dir=self.plan.user_data_dir,
            platform=self.plan.platform,
            mode=self.plan.mode,
            storage_state=self.manager.get_platform_storage_state(self.plan.platform),
        )
        page = await context.new_page()
        response = await page.goto(url, wait_until="domcontentloaded")
        return PageSnapshot(url=page.url, title=await page.title(), html=await page.content(), mode=self.mode, context_name=self.plan.context_name, status_code=response.status if response else 200)

    async def open_home(self) -> PageSnapshot:
        return await self.open_url(self.plan.home_url)

    async def open_search(self, keyword: str) -> PageSnapshot:
        for candidate in self.plan.search_urls:
            if keyword and keyword in candidate:
                return await self.open_url(candidate)
        return await self.open_url(self.plan.search_urls[0] if self.plan.search_urls else self.plan.home_url)

    async def close(self):
        await self.manager.close_context(self.plan.context_name)


class FakeManualAuthSession:
    """人工登录接管的 fake 会话实现。"""
    def __init__(self, manager, plan):
        self.manager = manager
        self.plan = plan
        self.mode = "fake"

    async def open_login(self) -> PageSnapshot:
        return PageSnapshot(
            url=self.plan.login_url,
            title=f"manual-auth:{self.plan.platform}",
            html=f"<html data-platform='{self.plan.platform}' data-mode='manual_auth_fake'></html>",
            mode=self.mode,
            context_name=self.plan.context_name,
            status_code=200,
        )

    async def export_storage_state(self) -> str:
        path = Path(self.plan.storage_state_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "platform": self.plan.platform,
            "mode": "fake",
            "exported_at": datetime.now().isoformat(),
            "manual_login": True,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        self.manager.register_context_meta(
            self.plan.context_name,
            platform=self.plan.platform,
            mode=self.plan.mode,
            storage_state_path=str(path),
            manual_login_completed=True,
            exported_at=payload["exported_at"],
        )
        return str(path)

    async def close(self):
        return None


class RealManualAuthSession:
    """按计划创建只读会话，并登记元数据。"""
    def __init__(self, manager, plan):
        self.manager = manager
        self.plan = plan
        self.mode = "real"

    async def open_login(self) -> PageSnapshot:
        context = await self.manager.ensure_context(
            self.plan.context_name,
            user_data_dir=self.plan.user_data_dir,
            platform=self.plan.platform,
            mode=self.plan.mode,
        )
        page = await context.new_page()
        response = await page.goto(self.plan.login_url, wait_until="domcontentloaded")
        return PageSnapshot(url=page.url, title=await page.title(), html=await page.content(), mode=self.mode, context_name=self.plan.context_name, status_code=response.status if response else 200)

    async def export_storage_state(self) -> str:
        context = await self.manager.ensure_context(
            self.plan.context_name,
            user_data_dir=self.plan.user_data_dir,
            platform=self.plan.platform,
            mode=self.plan.mode,
        )
        path = Path(self.plan.storage_state_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        await context.storage_state(path=str(path))
        exported_at = datetime.now().isoformat()
        self.manager.register_context_meta(
            self.plan.context_name,
            platform=self.plan.platform,
            mode=self.plan.mode,
            storage_state_path=str(path),
            manual_login_completed=True,
            exported_at=exported_at,
        )
        return str(path)

    async def close(self):
        await self.manager.close_context(self.plan.context_name)


class BrowserManager:
    """统一管理浏览器启动、context 复用与会话元数据。"""
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._contexts: Dict[str, BrowserContext] = {}
        self._context_meta: Dict[str, Dict[str, Any]] = {}

    def build_launch_options(self) -> Dict[str, Any]:
        options = {"headless": self.config.get("headless", False), "slow_mo": self.config.get("slow_mo", 1000), "args": list(self.config.get("launch_args", []))}
        proxy = self.config.get("proxy") or {}
        if proxy.get("server"):
            options["proxy"] = proxy
        if self.config.get("channel"):
            options["channel"] = self.config["channel"]
        return options

    def build_context_options(self, storage_state: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        options = {"viewport": self.config.get("viewport", {"width": 1920, "height": 1080}), "locale": self.config.get("locale", "zh-CN"), "timezone_id": self.config.get("timezone", "Asia/Shanghai")}
        if self.config.get("user_agent"):
            options["user_agent"] = self.config["user_agent"]
        if storage_state:
            options["storage_state"] = storage_state
        options.update(kwargs)
        return options

    def resolve_user_data_dir(self, name: str) -> Path:
        session_dir = Path(self.config.get("user_data_dir", "./browser_data")) / name
        session_dir.mkdir(parents=True, exist_ok=True)
        return session_dir

    def resolve_platform_storage_state_path(self, platform: str) -> Path:
        states_dir = Path(self.config.get("user_data_dir", "./browser_data")) / "states"
        states_dir.mkdir(parents=True, exist_ok=True)
        return states_dir / f"{platform}.json"

    def get_platform_storage_state(self, platform: str) -> Optional[str]:
        path = self.resolve_platform_storage_state_path(platform)
        return str(path) if path.exists() else None

    def storage_state_exists(self, platform: Optional[str] = None, context_name: Optional[str] = None) -> bool:
        if platform:
            return self.resolve_platform_storage_state_path(platform).exists()
        if context_name:
            meta = self.get_context_meta(context_name) or {}
            storage_state_path = meta.get("storage_state_path")
            return bool(storage_state_path and Path(storage_state_path).exists())
        return False

    def register_context_meta(self, name: str, platform: Optional[str] = None, mode: str = "default", user_data_dir: Optional[str] = None, **extra) -> Dict[str, Any]:
        previous = self._context_meta.get(name, {})
        meta = {**previous, "name": name, "platform": platform if platform is not None else previous.get("platform"), "mode": mode, "user_data_dir": user_data_dir if user_data_dir is not None else previous.get("user_data_dir"), **extra}
        self._context_meta[name] = meta
        return meta

    def get_context_meta(self, name: str) -> Optional[Dict[str, Any]]:
        return self._context_meta.get(name)

    def list_context_meta(self) -> List[Dict[str, Any]]:
        return [self._context_meta[name] for name in sorted(self._context_meta.keys())]

    def choose_session_mode(self) -> str:
        """根据配置决定当前应使用 fake 还是 real 模式。"""
        mode = self.config.get("session_mode", "fake")
        return "real" if mode == "real" and self.config.get("allow_real_browser", False) else "fake"

    async def create_readonly_session(self, plan):
        """按计划创建只读会话，并登记元数据。"""
        effective_mode = self.choose_session_mode()
        self.register_context_meta(plan.context_name, platform=plan.platform, mode=plan.mode, user_data_dir=plan.user_data_dir, requested_session_mode=self.config.get("session_mode", "fake"), effective_session_mode=effective_mode, home_url=plan.home_url, search_urls=plan.search_urls, storage_state_path=str(self.resolve_platform_storage_state_path(plan.platform)), storage_state_exists=self.storage_state_exists(platform=plan.platform))
        return RealReadonlySession(self, plan) if effective_mode == "real" else FakeReadonlySession(plan)

    async def create_manual_auth_session(self, plan):
        """按计划创建人工登录会话。"""
        effective_mode = self.choose_session_mode()
        self.register_context_meta(plan.context_name, platform=plan.platform, mode=plan.mode, user_data_dir=plan.user_data_dir, requested_session_mode=self.config.get("session_mode", "fake"), effective_session_mode=effective_mode, login_url=plan.login_url, home_url=plan.home_url, storage_state_path=plan.storage_state_path, storage_state_exists=self.storage_state_exists(platform=plan.platform))
        return RealManualAuthSession(self, plan) if effective_mode == "real" else FakeManualAuthSession(self, plan)

    async def start(self):
        self._playwright = await async_playwright().start()
        browser_type = self.config.get("type", "chromium")
        if browser_type == "chromium":
            self._browser = await self._playwright.chromium.launch(**self.build_launch_options())
        elif browser_type == "firefox":
            self._browser = await self._playwright.firefox.launch(**self.build_launch_options())
        elif browser_type == "webkit":
            self._browser = await self._playwright.webkit.launch(**self.build_launch_options())
        else:
            raise ValueError(f"Unsupported browser type: {browser_type}")

    async def stop(self):
        await self.close_all_contexts()
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None

    async def create_context(self, name: str, user_data_dir: Optional[str] = None, storage_state: Optional[str] = None, platform: Optional[str] = None, mode: str = "default", **kwargs) -> BrowserContext:
        if not self._browser:
            await self.start()
        resolved_dir = Path(user_data_dir) if user_data_dir else self.resolve_user_data_dir(name)
        resolved_dir.mkdir(parents=True, exist_ok=True)
        normalized_storage_state = storage_state if storage_state and Path(storage_state).exists() else None
        context = await self._browser.new_context(**self.build_context_options(storage_state=normalized_storage_state, **kwargs))
        self._contexts[name] = context
        self.register_context_meta(name=name, platform=platform, mode=mode, user_data_dir=str(resolved_dir), storage_state=normalized_storage_state)
        return context

    async def ensure_context(self, name: str, **kwargs) -> BrowserContext:
        return self._contexts.get(name) or await self.create_context(name, **kwargs)

    async def get_context(self, name: str) -> Optional[BrowserContext]:
        return self._contexts.get(name)

    async def create_page(self, context_name: str) -> Page:
        context = await self.get_context(context_name)
        if not context:
            raise ValueError(f"Context {context_name} does not exist")
        return await context.new_page()

    async def close_context(self, name: str):
        if name in self._contexts:
            await self._contexts[name].close()
            del self._contexts[name]

    async def close_all_contexts(self):
        for name in list(self._contexts.keys()):
            try:
                await self._contexts[name].close()
            except Exception:
                pass
        self._contexts.clear()
        self._context_meta.clear()
