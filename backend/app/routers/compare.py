from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CatalogProduct, Platform, PriceHistory, ProductPrice
from ..schemas import BasketIn, money
from ..services.comparison import basket, compare

router = APIRouter(prefix="/api/compare", tags=["price comparison"])


@router.get("")
def search(
    q: str = Query("", max_length=100),
    platform: list[str] | None = Query(None),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    in_stock: bool = False,
    sort: Literal["price_asc", "price_desc", "savings", "name"] = "price_asc",
    db: Session = Depends(get_db),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(422, "min_price cannot be more than max_price")
    return compare(db, q, platform, min_price, max_price, in_stock, sort)


@router.get("/platforms")
def platforms(db: Session = Depends(get_db)):
    return [{"code": p.code, "name": p.name} for p in db.scalars(select(Platform).order_by(Platform.id))]


@router.post("/basket")
def basket_total(data: BasketIn, db: Session = Depends(get_db)):
    return basket(db, data.items)


@router.get("/{product_id}/history")
def history(product_id: int, db: Session = Depends(get_db)):
    if db.get(CatalogProduct, product_id) is None:
        raise HTTPException(404, "Product not found")
    rows = db.execute(
        select(PriceHistory, ProductPrice)
        .join(ProductPrice, PriceHistory.product_price_id == ProductPrice.id)
        .where(ProductPrice.catalog_product_id == product_id)
        .order_by(PriceHistory.id.desc())
        .limit(100)
    )
    return [
        {"platform": p.platform.code, "price": money(h.price), "available": h.available, "recorded_at": h.recorded_at.isoformat()}
        for h, p in rows
    ]
