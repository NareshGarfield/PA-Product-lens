# 🔍 Price Lens — Personal Multi-Store Product Comparator

> **One search. Three storefronts. Zero subscriptions.**  
> A local, `$0/month` product comparison hub that pulls listings, pricing, discounts, ratings, and specifications from **Amazon.in**, **Flipkart**, and **Myntra** into a single dashboard—backed by SQLite caching and price-history tracking.

---

## ✨ What It Does

* **Parallel Store Lookup:** Queries Amazon.in, Flipkart, and Myntra concurrently using Playwright + `asyncio` instead of waiting on sequential page loads.
* **Unified Comparison View:** Displays side-by-side store cards, highlights the lowest-priced available match, and merges product specifications into a single table.
* **Smart Caching & Price History:** Caches recent searches in local SQLite (`data/price_lens.db`) to cut wait times and avoid unnecessary repeat hits, while logging prices over time so you can spot real discounts.
* **Distraction-Free Text & Spec Focus:** Built without heavy image rendering overhead so comparisons stay fast, clean, and readable.

---

## 🧭 How It Works

```text
                ┌─────────────────────────┐
                │   Streamlit UI (app.py) │
                └────────────┬────────────┘
                             │ Search Query / Force Refresh
                             ▼
                ┌─────────────────────────┐
                │     orchestrator.py     │
                │  (asyncio + TTL Cache)  │
                └──┬──────────┬─────────┬─┘
                   │          │         │
        ┌──────────▼─┐ ┌──────▼─────┐ ┌─▼──────────┐
        │ amazon.py  │ │flipkart.py │ │ myntra.py  │
        └──────────┬─┘ └──────┬─────┘ └─┬──────────┘
                   └──────────┼─────────┘
                              ▼
                ┌─────────────────────────┐
                │      normalizer.py      │
                │ (₹ Prices, Specs, Deal) │
                └────────────┬────────────┘
                             │
                             ▼
                ┌─────────────────────────┐
                │    SQLite (database.py) │
                │  Cache + Price History  │
                └─────────────────────────┘
```

---

## 🗂️ Project Structure

```text
price-lens/
├── app.py                  # Streamlit web dashboard (search, cards, price chart, spec matrix)
├── config.py               # Timeouts, cache TTL, user-agent, blocked asset rules, DB path
├── database.py             # SQLite initialization, TTL cache lookup/save, price history log
├── models.py               # Pydantic schemas (StoreListing, ComparisonResult)
├── normalizer.py           # INR parser, discount/spec normalizer, best-deal selector
├── orchestrator.py         # Parallel Playwright runner + cache coordinator
├── scrapers/
│   ├── base.py             # Shared Chromium context, asset blocking, human pacing
│   ├── amazon.py           # Amazon.in organic search & listing extractor
│   ├── flipkart.py         # Flipkart search & listing extractor
│   └── myntra.py           # Myntra search & listing extractor
├── requirements.txt        # Python dependencies
├── .gitignore              # Keeps .venv/, SQLite DB, and local artifacts out of Git
└── README.md
```

---

## 🚀 Quick Start (VS Code Terminal)

### 1. Create Virtual Environment & Install Dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

### 2. Launch the Dashboard

```bash
streamlit run app.py
```

Open the local URL shown in your terminal (typically `http://localhost:8501`), type a product query, and click **Compare**.

---

## 🛠️ Configuration Tweakables (`config.py`)

* `CACHE_TTL_HOURS`: How long cached search results stay fresh before re-fetching (default: `6` hours). Use **Force refresh** in the UI to bypass cache on demand.
* `MAX_RESULTS_PER_STORE`: Number of top items pulled per storefront per search (default: `3`).
* `BLOCKED_RESOURCE_TYPES` & `BLOCKED_DOMAINS`: Drops heavy media, fonts, and tracking scripts during page loads for faster responses.

---

## ⚠️ Personal Use & Reliability Notes

* **Built for personal, on-demand lookups:** Runs locally on your machine and triggers only when you initiate a search—avoid turning it into an aggressive automated scraper.
* **Selectors evolve over time:** E-commerce sites frequently update their HTML structure and anti-bot checks. If a store returns empty results, inspect the live page in your browser and update its CSS/DOM selectors inside `scrapers/`.
* **Keep local data private:** `.gitignore` excludes `.venv/` and `data/price_lens.db` so your local cache and price history stay on your machine.