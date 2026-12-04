import re
from urllib.parse import quote_plus, urljoin
from bs4 import BeautifulSoup

from config import MAX_RESULTS_PER_STORE
from models import StoreListing
from normalizer import parse_inr_price
from scrapers.base import BaseScraper


class MyntraScraper(BaseScraper):
    store_name = "myntra"
    base_url = "https://www.myntra.com"

    @staticmethod
    def _extract_style_id(url: str) -> str:
        match = re.search(r"/(\d+)/buy", url)
        return match.group(1) if match else url.rstrip("/").split("/")[-1]

    async def search(self, query: str, limit: int = MAX_RESULTS_PER_STORE) -> list[StoreListing]:
        slug = re.sub(r"[^a-z0-9]+", "-", query.strip().lower()).strip("-") or "search"
        search_url = f"{self.base_url}/{slug}?rawQuery={quote_plus(query)}"
        context = await self.new_context()
        page = await context.new_page()
        listings: list[StoreListing] = []

        try:
            html = await self.fetch_html(page, search_url, wait_selector="li.product-base")
            soup = BeautifulSoup(html, "lxml")

            for item in soup.select("li.product-base")[:limit]:
                link_el = item.select_one("a[href]")
                brand_el = item.select_one(".product-brand")
                name_el = item.select_one(".product-product")
                price_el = item.select_one(".product-discountedPrice, .product-price")
                mrp_el = item.select_one(".product-strike")
                img_el = item.select_one("picture img, img")

                if not link_el:
                    continue

                full_url = urljoin(self.base_url, str(link_el["href"]))
                brand = brand_el.get_text(strip=True) if brand_el else None
                product_name = name_el.get_text(strip=True) if name_el else ""
                full_title = f"{brand} {product_name}".strip() if brand else product_name

                if not full_title:
                    continue

                selling_price = parse_inr_price(price_el.get_text(strip=True) if price_el else None)
                mrp = parse_inr_price(mrp_el.get_text(strip=True) if mrp_el else None)

                specs: dict[str, str] = {}
                if brand:
                    specs["Brand"] = brand

                listings.append(
                    StoreListing(
                        store=self.store_name,
                        product_id=self._extract_style_id(full_url),
                        url=full_url,
                        title=full_title,
                        brand=brand,
                        image_url=str(img_el["src"]) if img_el and img_el.get("src") else None,
                        selling_price=selling_price,
                        mrp=mrp if mrp else selling_price,
                        specifications=specs,
                    )
                )
        finally:
            await context.close()

        return listings