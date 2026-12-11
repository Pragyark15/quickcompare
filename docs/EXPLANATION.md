# Technical explanation (Task 5)

Read the named file for each answer before the interview.

## 60-second summary

React calls a FastAPI REST API backed by PostgreSQL. A background pipeline collects listings, matches the same product across platforms and stores prices; search reads only the database. The marketplace splits each order by vendor, calculates commission and tracks payout settlement.

## One request, end to end: checkout (`services/orders.py`)

1. React posts product ids and quantities. No prices: the server never trusts them.
2. Pydantic validates the body; the JWT identifies the user; the role is read from the database.
3. For each product, one SQL statement does `quantity = quantity - n WHERE quantity >= n`. If no row changes, everything rolls back with 409.
4. Items are grouped by vendor; vendor orders, commissions and payment are saved in the same transaction.

## Likely questions

**Two people buy the last item?** The conditional UPDATE is atomic, so only one succeeds (`tests/test_concurrency.py`).

**Vendor clicks cancel twice?** Status changes use `WHERE status = old_status`, so stock is restored once.

**Authentication?** bcrypt password hashes; signed JWT with expiry. Authentication is who you are, authorisation is what you may do (`security.py`).

**Why can't a vendor edit another's product?** Every query checks `vendor_id`; others get 404.

**Why integer paise?** `0.1 + 0.2 != 0.3` in floating point.

**How is the lowest price chosen?** Minimum among in-stock offers; ties are all highlighted (`services/comparison.py`).

**Why can the cheapest item not be the cheapest basket?** Delivery fees and free-delivery thresholds. In the sample data one milk is cheapest on Zepto (₹32) but the basket total is lowest on Instamart (₹53 against ₹62).

**What if scraping fails?** The whole source is read before writing; on error nothing changes, the run is logged and old prices show their timestamp.

**What if a CAPTCHA appears?** Stop and use a permitted source.

**Where is the AI?** Optional: with `ANTHROPIC_API_KEY`, an LLM turns a free-text search into JSON filters, with a rule-based fallback (`services/search.py`). Without a key it is rules and fuzzy matching, which is not AI.

**What would you change to scale?** Alembic migrations, Redis cache, a separate worker queue for collection, database full-text search instead of filtering in Python, pagination on comparison and order lists, per-location prices.

**SQLite or PostgreSQL?** SQLite for zero-setup demos, PostgreSQL for real use; tests ran on both.
