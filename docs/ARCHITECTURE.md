# Architecture

```mermaid
flowchart LR
  UI[React SPA] -->|REST + JWT| API[FastAPI]
  API --> S[Services: orders, comparison, search, matching]
  S --> DB[(PostgreSQL / SQLite)]
  P[Pipeline sources: sample, JSON feed, browser] --> R[Runner: validate, match, upsert]
  SCH[Scheduler / admin button / CLI] --> R
  R --> DB
  S -. optional .-> AI[LLM query parser]
```

| Layer | Folder | Job |
|---|---|---|
| Routers | `app/routers` | HTTP, permissions, status codes |
| Schemas | `app/schemas.py` | Validate input, shape output |
| Services | `app/services` | Business rules |
| Models | `app/models.py` | Tables and relationships |
| Pipeline | `app/pipeline` | Collect and normalise price data |

Search requests never call a platform. The pipeline writes prices to the database in the background and the API reads only the database, so a slow or blocked source cannot break the site.

## Order lifecycle

```mermaid
stateDiagram-v2
  [*] --> placed
  placed --> accepted
  accepted --> packed
  packed --> shipped
  shipped --> delivered
  placed --> cancelled
  accepted --> cancelled
  packed --> cancelled
```

## Splitting, commission, settlement (bonus)

1. Checkout reduces stock and creates one `orders` row plus one `vendor_orders` row per vendor, all in one transaction.
2. Each vendor order gets a `commissions` row: `commission = subtotal × percent`, rounded half-up to paise; `payout = subtotal − commission`. The percent is copied, so later rate changes do not alter old orders.
3. Settlement state: `pending → eligible` (delivered) `→ settled` (admin pays), or `void` (cancelled).
4. Cancelling one vendor's part restocks only its items and refunds (online) or stops collecting (COD) only its amount.

With a real gateway: create a payment order, confirm it from a signature-verified webhook (never from the browser), and pay vendors through the gateway's split-payment product.
