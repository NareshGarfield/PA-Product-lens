import re
from urllib.parse import quote_plus, urljoin
from bs4 import BeautifulSoup

from config import MAX_RESULTS_PER_STORE
from models import StoreListing
from normalizer import parse_inr_price
from scrapers.base import BaseScraper


class AmazonScraper(BaseScraper):
    store_name = "amazon_in"
    base_url = "https://www.amazon.in"

    @staticmethod
    def _extract_asin(url: str) -> str:
        match = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", url)
        return match.group(1) if match else url[-12:]

    async def search(self, query: str, limit: int = MAX_RESULTS_PER_STORE) -> list[StoreListing]:
        search_url = f"{self.base_url}/s?k={quote_plus(query)}"
        context = await self.new_context()
        page = await context.new_page()
        listings: list[StoreListing] = []

        try:
            html = await self.fetch_html(page, search_url, wait_selector="[data-component-type='s-search-result']")
            soup = BeautifulSoup(html, "lxml")
            cards = soup.select("[data-component-type='s-search-result']")

            for card in cards:
                if len(listings) >= limit:
                    break

                # Skip sponsored placements
                if card.select_one(".puis-label-popover-default, [aria-label*='Sponsored']"):
                    continue

                title_el = card.select_one("h2 a span, h2 span")
                link_el = card.select_one("h2 a, a.a-link-normal.s-no-outline")
                price_el = card.select_one(".a-price .a-offscreen")
                mrp_el = card.select_one(".a-price.a-text-price .a-offscreen")
                img_el = card.select_one("img.s-image")
                rating_el = card.select_one("span.a-icon-alt")

                if not title_el or not link_el:
                    continue

                href = link_el.get("href", "")
                full_url = urljoin(self.base_url, str(href))
                asin = self._extract_asin(full_url)
                title = title_el.get_text(strip=True)
                selling_price = parse_inr_price(price_el.get_text(strip=True) if price_el else None)
                mrp = parse_inr_price(mrp_el.get_text(strip=True) if mrp_el else None)

                rating = None
                if rating_el:
                    m = re.search(r"([\d.]+)", rating_el.get_text())
                    if m:
                        rating = float(m.group(1))

                specs: dict[str, str] = {}
                brand = title.split()[0] if title else None

                listings.append(
                    StoreListing(
                        store=self.store_name,
                        product_id=asin,
                        url=full_url,
                        title=title,
                        brand=brand,
                        image_url=str(img_el["src"]) if img_el and img_el.get("src") else None,
                        selling_price=selling_price,
                        mrp=mrp,
                        rating=rating,
                        specifications=specs,
                    )
                )
        finally:
            await context.close()

        return listings