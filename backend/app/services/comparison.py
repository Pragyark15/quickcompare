from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import utcnow
from ..models import CatalogProduct, Platform, ProductPrice
from ..schemas import money
from .search import matches, understand

STALE_AFTER = timedelta(hours=1)


def delivery_fee(platform: Platform, subtotal: Decimal) -> Decimal:
    if platform.free_delivery_above and subtotal >= platform.free_delivery_above:
        return Decimal("0")
    return platform.delivery_fee


def offer_out(price: ProductPrice) -> dict:
    discount = 0
    if price.mrp and price.mrp > price.price:
        discount = round(float((price.mrp - price.price) / price.mrp * 100))
    return {
        "platform": price.platform.code,
        "platform_name": price.platform.name,
        "title": price.title,
        "price": money(price.price),
        "mrp": money(price.mrp),
        "discount_percent": discount,
        "available": price.available,
        "eta_minutes": price.platform.eta_minutes,
        "delivery_fee": money(price.platform.delivery_fee),
        "free_delivery_above": money(price.platform.free_delivery_above),
        "updated_at": price.updated_at.isoformat(),
        "stale": utcnow() - price.updated_at > STALE_AFTER,
        "source": price.source,
        "lowest": False,
    }


def compare(
    db: Session,
    q: str = "",
    platforms: list[str] | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    in_stock: bool = False,
    sort: str = "price_asc",
) -> dict:
    parsed = understand(q)
    low = min_price if min_price is not None else parsed.min_price
    high = max_price if max_price is not None else parsed.max_price

    query = select(CatalogProduct).options(selectinload(CatalogProduct.prices).selectinload(ProductPrice.platform))
    results = []
    for product in db.scalars(query):
        titles = " ".join([product.name, *(p.title for p in product.prices)])
        if parsed.text and not matches(parsed.text, titles):
            continue
        offers = [offer_out(p) for p in product.prices if not platforms or p.platform.code in platforms]
        available = [o["price"] for o in offers if o["available"]]
        best = min(available) if available else None
        if in_stock and best is None:
            continue
        if (low is not None or high is not None) and (
            best is None or (low is not None and best < low) or (high is not None and best > high)
        ):
            continue
        if not offers:
            continue
        for offer in offers:
            offer["lowest"] = offer["available"] and offer["price"] == best
        offers.sort(key=lambda o: (not o["available"], o["price"], o["eta_minutes"]))
        results.append(
            {
                "id": product.id,
                "name": product.name,
                "image_url": product.image_url,
                "best_price": best,
                "savings": round(max(available) - best, 2) if available else 0,
                "offers": offers,
            }
        )

    # Products with no available offer always go last, whatever the sort.
    keys = {
        "price_asc": lambda r: r["best_price"] or 0,
        "price_desc": lambda r: -(r["best_price"] or 0),
        "savings": lambda r: -r["savings"],
        "name": lambda r: r["name"].lower(),
    }
    results.sort(key=lambda r: (r["best_price"] is None, keys[sort](r), r["name"]))
    return {"query": parsed.__dict__, "count": len(results), "results": results}


def basket(db: Session, lines) -> dict:
    """Total cost of a whole cart on each platform, including delivery fees."""
    wanted: dict[int, int] = {}
    for line in lines:
        wanted[line.catalog_product_id] = wanted.get(line.catalog_product_id, 0) + line.quantity
    names = {p.id: p.name for p in db.scalars(select(CatalogProduct).where(CatalogProduct.id.in_(wanted)))}
    if len(names) != len(wanted):
        raise HTTPException(404, "Unknown product in basket")

    cheapest: dict[tuple[int, int], ProductPrice] = {}
    for price in db.scalars(select(ProductPrice).where(ProductPrice.catalog_product_id.in_(wanted), ProductPrice.available)):
        key = (price.platform_id, price.catalog_product_id)
        if key not in cheapest or price.price < cheapest[key].price:
            cheapest[key] = price

    totals = []
    for platform in db.scalars(select(Platform).order_by(Platform.id)):
        missing = [names[i] for i in wanted if (platform.id, i) not in cheapest]
        subtotal = sum((cheapest[platform.id, i].price * q for i, q in wanted.items() if (platform.id, i) in cheapest), Decimal("0"))
        fee = delivery_fee(platform, subtotal) if subtotal else Decimal("0")
        totals.append(
            {
                "platform": platform.code,
                "platform_name": platform.name,
                "subtotal": money(subtotal),
                "delivery_fee": money(fee),
                "total": money(subtotal + fee),
                "eta_minutes": platform.eta_minutes,
                "missing": missing,
                "complete": not missing,
            }
        )
    totals.sort(key=lambda t: (not t["complete"], len(t["missing"]), t["total"], t["eta_minutes"]))
    best = totals[0]["platform"] if totals and totals[0]["complete"] else None
    return {"best_platform": best, "platforms": totals}
