from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field


class StoreListing(BaseModel):
    store: str  # "amazon_in" | "flipkart" | "myntra"
    product_id: str
    url: str
    title: str
    brand: Optional[str] = None
    image_url: Optional[str] = None

    # Pricing & availability
    selling_price: Optional[float] = None
    mrp: Optional[float] = None
    discount_percent: Optional[int] = None
    in_stock: bool = True
    delivery_estimate: Optional[str] = None

    # Ratings & seller details
    rating: Optional[float] = None
    rating_count: Optional[int] = None
    seller_name: Optional[str] = None
    return_policy: Optional[str] = None

    # Specs & variants
    highlights: list[str] = Field(default_factory=list)
    specifications: dict[str, str] = Field(default_factory=dict)
    available_variants: list[str] = Field(default_factory=list)

    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ComparisonResult(BaseModel):
    query: str
    listings_by_store: dict[str, list[StoreListing]] = Field(default_factory=dict)
    best_deal: Optional[StoreListing] = None
    spec_comparison: dict[str, dict[str, str]] = Field(default_factory=dict)