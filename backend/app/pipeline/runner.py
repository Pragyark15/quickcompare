"""fetch -> validate -> match -> save. One platform failing never affects the others.

Run by hand:  python -m app.pipeline.runner
"""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import Base, SessionLocal, engine, utcnow
from ..models import CatalogProduct, Platform, PriceHistory, ProductPrice, RefreshRun
from ..services.matching import best_match
from .base import Source, SourceError
from .sources import JsonFeedSource, MockSource

log = logging.getLogger(__name__)

PLATFORM_CODES = ("blinkit", "zepto", "instamart")


def configured_sources() -> list[Source]:
    sources = []
    for code in PLATFORM_CODES:
        if settings.feed_url and settings.feed_platform == code:
            sources.append(JsonFeedSource(code, settings.feed_url, settings.feed_token))
        else:
            sources.append(MockSource(code))
    return sources


def save_listings(db: Session, platform: Platform, source: str, listings) -> int:
    catalog = list(db.scalars(select(CatalogProduct)))
    existing = {p.external_id: p for p in db.scalars(select(ProductPrice).where(ProductPrice.platform_id == platform.id))}
    taken = {p.catalog_product_id: p.external_id for p in existing.values()}
    now = utcnow()
    seen = set()

    for item in listings:
        if item.external_id in seen:
            continue
        seen.add(item.external_id)
        row = existing.get(item.external_id)
        if row is None:
            # One listing per platform per catalog product.
            product = best_match(item.title, [c for c in catalog if c.id not in taken])
            if product is None:
                name = item.title
                if any(c.name == name for c in catalog):
                    name = f"{item.title} ({platform.name} {item.external_id})"[:200]
                product = CatalogProduct(name=name, image_url=item.image_url)
                db.add(product)
                db.flush()
                catalog.append(product)
            row = ProductPrice(catalog_product_id=product.id, platform_id=platform.id, external_id=item.external_id)
            db.add(row)
            existing[item.external_id] = row
            taken[product.id] = item.external_id
            changed = True
        else:
            changed = row.price != item.price or row.available != item.available
        row.title, row.price, row.mrp = item.title, item.price, item.mrp
        row.available, row.source, row.updated_at = item.available, source, now
        db.flush()
        if changed:
            db.add(PriceHistory(product_price_id=row.id, price=item.price, available=item.available, recorded_at=now))

    # A complete read no longer lists these, so they are not on sale any more.
    for external_id, row in existing.items():
        if external_id not in seen and row.available:
            row.available, row.updated_at = False, now
            db.add(PriceHistory(product_price_id=row.id, price=row.price, available=False, recorded_at=now))
    return len(seen)


def refresh_source(db: Session, source: Source) -> dict:
    platform = db.scalar(select(Platform).where(Platform.code == source.platform))
    result = {"platform": source.platform, "source": source.name, "status": "ok", "listings": 0, "error": ""}
    try:
        if platform is None:
            raise SourceError("Unknown platform")
        listings = list(source.fetch())  # read everything before touching the database
        if not listings:
            raise SourceError("Source returned no listings")
        result["listings"] = save_listings(db, platform, source.name, listings)
    except Exception as error:
        db.rollback()
        log.warning("Refresh of %s failed: %s", source.platform, error)
        result |= {"status": "failed", "error": str(error)[:500]}
    db.add(RefreshRun(platform_code=source.platform, source=source.name, status=result["status"],
                      listings=result["listings"], error=result["error"]))
    db.commit()
    return result


def refresh_all(db: Session, sources: list[Source] | None = None) -> list[dict]:
    return [refresh_source(db, s) for s in (sources or configured_sources())]


if __name__ == "__main__":
    from ..seed import ensure_platforms

    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        ensure_platforms(session)
        for line in refresh_all(session):
            print(line)
