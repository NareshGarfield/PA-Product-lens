import re
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse
from bs4 import BeautifulSoup

from config import MAX_RESULTS_PER_STORE
from models import StoreListing
from normalizer import parse_inr_price
from scrapers.base import BaseScraper


class FlipkartScraper(BaseScraper):
    store_name = "flipkart"
    base_url = "https://www.flipkart.com"

    @staticmethod
    def _extract_pid(url: str) -> str:
        parsed = urlparse(url)
        pid = parse_qs(parsed.query).get("pid", [None])[0]
        if pid:
            return pid
        match = re.search(r"/p/([a-zA-Z0-9]+)", parsed.path)
        return match.group(1) if match else parsed.path[-14:]

    async def search(self, query: str, limit: int = MAX_RESULTS_PER_STORE) -> list[StoreListing]:
        search_url = f"{self.base_url}/search?q={quote_plus(query)}"
        context = await self.new_context()
        page = await context.new_page()
        listings: list[StoreListing] = []

        try:
            html = await self.fetch_html(page, search_url)
            soup = BeautifulSoup(html, "lxml")

            # Flipkart uses anchor tags containing product links
            seen_urls: set[str] = set()
            for anchor in soup.select("a[href*='/p/']"):
                if len(listings) >= limit:
                    break

                href = str(anchor.get("href", ""))
                full_url = urljoin(self.base_url, href)
                if full_url in seen_urls:
                    continue

                card = anchor.find_parent("div", attrs={"data-id": True}) or anchor.parent
                if not card:
                    continue

                text_blocks = [t.strip() for t in card.stripped_strings if t.strip()]
                if not text_blocks:
                    continue

                title = next((t for t in text_blocks if len(t) > 15 and "₹" not in t), None)
                price_text = next((t for t in text_blocks if t.startswith("₹")), None)
                selling_price = parse_inr_price(price_text)

                if not title or selling_price is None:
                    continue

                seen_urls.add(full_url)
                img_el = card.select_one("img")

                # Extract highlight list items if present
                highlights = [
                    li.get_text(" ", strip=True)
                    for li in card.select("ul li")
                    if li.get_text(strip=True)
                ]
                specs: dict[str, str] = {}
                for idx, h in enumerate(highlights, start=1):
                    specs[f"Highlight {idx}"] = h

                listings.append(
                    StoreListing(
                        store=self.store_name,
                        product_id=self._extract_pid(full_url),
                        url=full_url,
                        title=title,
                        brand=title.split()[0] if title else None,
                        image_url=str(img_el["src"]) if img_el and img_el.get("src") else None,
                        selling_price=selling_price,
                        highlights=highlights,
                        specifications=specs,
                    )
                )
        finally:
            await context.close()

        return listings