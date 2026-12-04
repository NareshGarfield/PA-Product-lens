import re
from typing import Optional
from rapidfuzz import fuzz

from models import ComparisonResult, StoreListing

SPEC_KEY_ALIASES: dict[str, list[str]] = {
    "Brand": ["brand", "manufacturer", "brand name"],
    "Model": ["model", "model name", "model number", "style code", "item model number"],
    "Color": ["color", "colour", "color name"],
    "Weight": ["weight", "item weight", "net weight", "product weight"],
    "Material": ["material", "fabric", "outer material", "sole material"],
    "Dimensions": ["dimensions", "item dimensions", "product dimensions", "package dimensions"],
    "Warranty": ["warranty", "warranty summary", "domestic warranty"],
}


def parse_inr_price(raw_text: Optional[str]) -> Optional[float]:
    if not raw_text:
        return None
    cleaned = re.sub(r"[^\d.]", "", raw_text.replace(",", ""))
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_discount_percent(
    selling_price: Optional[float],
    mrp: Optional[float],
    raw_discount: Optional[str] = None,
) -> Optional[int]:
    if selling_price and mrp and mrp > selling_price and mrp > 0:
        return round(((mrp - selling_price) / mrp) * 100)
    if raw_discount:
        match = re.search(r"(\d+)\s*%", raw_discount)
        if match:
            return int(match.group(1))
    return None


def canonical_spec_key(raw_key: str) -> str:
    lowered = raw_key.strip().lower()
    for standard_key, aliases in SPEC_KEY_ALIASES.items():
        if lowered == standard_key.lower() or any(alias in lowered for alias in aliases):
            return standard_key
    return raw_key.strip().title()


def normalize_listing(listing: StoreListing) -> StoreListing:
    if listing.selling_price is not None and listing.mrp is not None:
        listing.discount_percent = parse_discount_percent(
            listing.selling_price, listing.mrp, str(listing.discount_percent or "")
        )

    if listing.image_url:
        cleaned_img = listing.image_url.strip()
        if cleaned_img.startswith("//"):
            cleaned_img = f"https:{cleaned_img}"
        listing.image_url = cleaned_img if cleaned_img.startswith(("http://", "https://")) else None
    else:
        listing.image_url = None

    normalized_specs: dict[str, str] = {}
    for k, v in listing.specifications.items():
        key = canonical_spec_key(k)
        val = v.strip()
        if key and val and key not in normalized_specs:
            normalized_specs[key] = val
    listing.specifications = normalized_specs

    if not listing.brand and "Brand" in normalized_specs:
        listing.brand = normalized_specs["Brand"]

    return listing


def build_comparison(query: str, raw_by_store: dict[str, list[StoreListing]]) -> ComparisonResult:
    listings_by_store: dict[str, list[StoreListing]] = {}
    all_listings: list[StoreListing] = []

    for store, items in raw_by_store.items():
        normalized_items = [normalize_listing(item) for item in items]
        listings_by_store[store] = normalized_items
        all_listings.extend(normalized_items)

    # Pick best matching / lowest-priced available item
    priced_items = [item for item in all_listings if item.selling_price is not None and item.in_stock]
    best_deal: Optional[StoreListing] = None
    if priced_items:
        best_deal = min(
            priced_items,
            key=lambda x: (
                x.selling_price,
                -fuzz.token_set_ratio(query.lower(), x.title.lower()),
            ),
        )

    # Build unified spec matrix across top result per store
    spec_keys: list[str] = []
    top_by_store: dict[str, StoreListing] = {}
    for store, items in listings_by_store.items():
        if items:
            top_by_store[store] = items[0]
            for key in items[0].specifications:
                if key not in spec_keys:
                    spec_keys.append(key)

    spec_comparison: dict[str, dict[str, str]] = {}
    for key in spec_keys:
        row: dict[str, str] = {}
        for store, listing in top_by_store.items():
            row[store] = listing.specifications.get(key, "—")
        spec_comparison[key] = row

    return ComparisonResult(
        query=query,
        listings_by_store=listings_by_store,
        best_deal=best_deal,
        spec_comparison=spec_comparison,
    )