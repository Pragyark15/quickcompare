# Database design

Full PostgreSQL DDL: [schema.sql](schema.sql)

```mermaid
erDiagram
  USERS ||--o| VENDORS : "owns"
  USERS ||--o{ ORDERS : places
  VENDORS ||--o{ PRODUCTS : sells
  CATEGORIES ||--o{ PRODUCTS : groups
  PRODUCTS ||--|| INVENTORY : stocks
  ORDERS ||--|{ VENDOR_ORDERS : "split into"
  VENDORS ||--o{ VENDOR_ORDERS : fulfils
  VENDOR_ORDERS ||--|{ ORDER_ITEMS : contains
  PRODUCTS ||--o{ ORDER_ITEMS : "bought as"
  ORDERS ||--|| PAYMENTS : "paid by"
  VENDOR_ORDERS ||--|| COMMISSIONS : earns
  CATALOG_PRODUCTS ||--o{ PRODUCT_PRICES : "priced as"
  PLATFORMS ||--o{ PRODUCT_PRICES : lists
  PRODUCT_PRICES ||--o{ PRICE_HISTORY : tracks
```

All 11 expected entities exist. Four tables were added:

| Table | Why |
|---|---|
| `vendor_orders` | Each vendor needs its own status and subtotal |
| `catalog_products` | One canonical product to match platform listings to |
| `price_history` | Price changes over time |
| `refresh_runs` | Log of data collection successes and failures |

## Decisions

- **Marketplace `products` and `catalog_products` are separate.** The first are items our vendors sell; the second are comparison entries for other platforms.
- **Money is stored as integer paise** to avoid floating-point errors.
- **Order items copy name and price**, so history stays correct after edits.
- **Products are soft-deleted** (`is_active`), because orders reference them.
- **Constraints back up the code:** `quantity >= 0`, `price > 0`, unique email, one inventory row per product, one vendor order per (order, vendor), one listing per (platform, external id).
