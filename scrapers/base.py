import asyncio
import random
from typing import Any
from playwright.async_api import Browser, BrowserContext, Page, Playwright, Route

from config import BLOCKED_DOMAINS, BLOCKED_RESOURCE_TYPES, REQUEST_TIMEOUT_MS, USER_AGENT


class BaseScraper:
    store_name: str = "base"

    def __init__(self, playwright: Playwright, browser: Browser) -> None:
        self.playwright = playwright
        self.browser = browser

    async def _route_handler(self, route: Route) -> None:
        request = route.request
        url = request.url.lower()
        if request.resource_type in BLOCKED_RESOURCE_TYPES or any(
            domain in url for domain in BLOCKED_DOMAINS
        ):
            await route.abort()
            return
        await route.continue_()

    async def new_context(self) -> BrowserContext:
        context = await self.browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1366, "height": 768},
            locale="en-IN",
            timezone_id="Asia/Kolkata",
        )
        await context.route("**/*", self._route_handler)
        return context

    async def human_pause(self, min_sec: float = 0.6, max_sec: float = 1.5) -> None:
        await asyncio.sleep(random.uniform(min_sec, max_sec))

    async def fetch_html(self, page: Page, url: str, wait_selector: str | None = None) -> str:
        await page.goto(url, wait_until="domcontentloaded", timeout=REQUEST_TIMEOUT_MS)
        if wait_selector:
            try:
                await page.wait_for_selector(wait_selector, timeout=8000)
            except Exception:
                pass
        await self.human_pause()
        return await page.content()

    async def search(self, query: str, limit: int = 3) -> list[Any]:
        raise NotImplementedError("Subclasses must implement search()")