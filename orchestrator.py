import asyncio
from playwright.async_api import async_playwright

from config import MAX_RESULTS_PER_STORE, USER_AGENT
from database import get_cached_listings, save_cached_listings
from models import ComparisonResult, StoreListing
from normalizer import build_comparison
from scrapers.amazon import AmazonScraper
from scrapers.flipkart import FlipkartScraper
from scrapers.myntra import MyntraScraper

import subprocess
import sys
from pathlib import Path

import subprocess, sys
subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=False)

_BROWSER_READY = False


def ensure_chromium_installed() -> None:
    global _BROWSER_READY
    if _BROWSER_READY:
        return

    # Check if Playwright's default ms-playwright cache already has chromium
    cache_dir = Path.home() / ".cache" / "ms-playwright"
    if cache_dir.exists() and any(cache_dir.glob("chromium-*")):
        _BROWSER_READY = True
        return

    subprocess.run(
        [sys.executable, "-m", "playwright", "install", "chromium"],
        check=True,
    )
    _BROWSER_READY = True

async def _run_store_scraper(
    scraper_cls,
    playwright,
    browser,
    query: str,
    force_refresh: bool,
    limit: int,
) -> tuple[str, list[StoreListing]]:
    scraper = scraper_cls(playwright, browser)
    store_name = scraper.store_name

    if not force_refresh:
        cached = get_cached_listings(query, store_name)
        if cached is not None:
            return store_name, cached

    try:
        results = await asyncio.wait_for(scraper.search(query, limit=limit), timeout=30.0)
        save_cached_listings(query, store_name, results)
        return store_name, results
    except Exception:
        return store_name, []


async def compare_product_async(
    query: str,
    force_refresh: bool = False,
    limit: int = MAX_RESULTS_PER_STORE,
) -> ComparisonResult:
    raw_by_store: dict[str, list[StoreListing]] = {
        "amazon_in": [],
        "flipkart": [],
        "myntra": [],
    }

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        try:
            tasks = [
                _run_store_scraper(AmazonScraper, p, browser, query, force_refresh, limit),
                _run_store_scraper(FlipkartScraper, p, browser, query, force_refresh, limit),
                _run_store_scraper(MyntraScraper, p, browser, query, force_refresh, limit),
            ]
            completed = await asyncio.gather(*tasks)
            for store_name, items in completed:
                raw_by_store[store_name] = items
        finally:
            await browser.close()

    return build_comparison(query, raw_by_store)


def compare_product(
    query: str,
    force_refresh: bool = False,
    limit: int = MAX_RESULTS_PER_STORE,
) -> ComparisonResult:
    return asyncio.run(compare_product_async(query, force_refresh=force_refresh, limit=limit))