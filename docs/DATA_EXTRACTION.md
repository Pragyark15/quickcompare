# Collecting data from Blinkit and Zepto

## Position

The assignment asks for **permitted data sources**. This project therefore does not bypass Cloudflare or CAPTCHAs, rotate proxies to dodge blocks, spoof devices or reuse private app tokens. A block means "stop". It ships with sample data and has **not** been run against Blinkit or Zepto.

## Order of preference

1. Official or partner API / product feed, with written permission.
2. A licensed data provider.
3. Browser automation, only on pages where the terms and `robots.txt` allow it or you have permission.

Check each platform's current terms of use before option 3.

## Pipeline

`source.fetch() → validate → match → upsert price → history → run log`

| Skill asked for | Where |
|---|---|
| Requests and APIs (`httpx`, same model as `requests`) | `pipeline/polite.py`, `JsonFeedSource` |
| JSON parsing, response analysis | `to_listing` with a field map |
| BeautifulSoup | `parse_html` |
| Playwright | `BrowserSource` (captures the JSON the page loads) |
| Pagination | cursor loop with loop detection and page cap |
| Rate limits | minimum interval, `Retry-After`, exponential backoff |
| Errors | retry 429/5xx; stop on 401/403/CAPTCHA; keep old data |
| Scheduled refresh | `scheduler()` in `main.py` every `REFRESH_MINUTES`; or cron: `python -m app.pipeline.runner` |
| Product matching | `services/matching.py` |

Demo: `python -m app.pipeline.demo --browser`

## How to analyse a site's API responses

Open the page in your browser's developer tools, go to Network → Fetch/XHR, search for a product, and find the response containing names and prices. Note its URL, paging parameter and field names. This is for understanding the data shape; calling a private endpoint still needs permission.

## Plugging in a real feed

Set `FEED_PLATFORM=zepto`, `FEED_URL=…`, `FEED_TOKEN=…`. Expected response:

```json
{"items": [{"id": "1", "title": "Amul Milk 500ml", "price": 32, "mrp": 35, "available": true}], "next": null}
```

Different field names or pagination need a small change in `sources.py`. Remove that platform's sample rows (start with a fresh database) before switching.

## Matching

Pack size must be identical (`1kg` = `1000 g`, pack count included), variant words must not differ (`toned` vs `full cream`), then word overlap must be at least 0.6. A false match shows a wrong price, so it prefers to create a new entry. At larger scale: match on barcode if available, else text embeddings with a manual review queue.

## Location and delivery time

Quick-commerce price and stock depend on the delivery address. This version stores one sample location and a fixed ETA and fee per platform. Real data needs a location (pincode) column on prices and ETAs.
