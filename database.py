import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Optional

from config import CACHE_TTL_HOURS, DB_PATH
from models import StoreListing


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cached_searches (
                cache_key TEXT PRIMARY KEY,
                query TEXT NOT NULL,
                store TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                store TEXT NOT NULL,
                product_id TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                selling_price REAL NOT NULL,
                mrp REAL,
                recorded_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def _make_cache_key(query: str, store: str) -> str:
    normalized = f"{store}:{query.strip().lower()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def get_cached_listings(query: str, store: str) -> Optional[list[StoreListing]]:
    key = _make_cache_key(query, store)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=CACHE_TTL_HOURS)

    with get_connection() as conn:
        row = conn.execute(
            "SELECT payload_json, created_at FROM cached_searches WHERE cache_key = ?",
            (key,),
        ).fetchone()

    if not row:
        return None

    created_at = datetime.fromisoformat(row["created_at"])
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    if created_at < cutoff:
        return None

    raw_items = json.loads(row["payload_json"])
    return [StoreListing.model_validate(item) for item in raw_items]


def save_cached_listings(query: str, store: str, listings: list[StoreListing]) -> None:
    key = _make_cache_key(query, store)
    now_iso = datetime.now(timezone.utc).isoformat()
    payload_json = json.dumps([item.model_dump(mode="json") for item in listings])

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO cached_searches (cache_key, query, store, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                query = excluded.query,
                store = excluded.store,
                payload_json = excluded.payload_json,
                created_at = excluded.created_at
            """,
            (key, query, store, payload_json, now_iso),
        )

        for item in listings:
            if item.selling_price is not None:
                conn.execute(
                    """
                    INSERT INTO price_history (
                        store, product_id, title, url, selling_price, mrp, recorded_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.store,
                        item.product_id,
                        item.title,
                        item.url,
                        item.selling_price,
                        item.mrp,
                        now_iso,
                    ),
                )
        conn.commit()


def get_price_history(store: str, product_id: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT selling_price, mrp, recorded_at
            FROM price_history
            WHERE store = ? AND product_id = ?
            ORDER BY recorded_at ASC
            """,
            (store, product_id),
        ).fetchall()
    return [dict(r) for r in rows]