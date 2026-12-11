"""Public catalogue plus customer checkout and order history."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Category, Order, Product, User, Vendor
from ..schemas import CheckoutIn, order_out, product_out
from ..security import require_customer
from ..services.orders import place_order

router = APIRouter(prefix="/api", tags=["shop"])


def visible_products():
    return select(Product).join(Vendor).where(Product.is_active, Vendor.status == "approved")


@router.get("/categories")
def categories(db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name} for c in db.scalars(select(Category).order_by(Category.name))]


@router.get("/products")
def products(
    q: str = Query("", max_length=100),
    category_id: int | None = None,
    sort: Literal["name", "price_asc", "price_desc"] = "name",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = visible_products()
    for word in q.split():
        query = query.where(Product.name.icontains(word, autoescape=True))
    if category_id:
        query = query.where(Product.category_id == category_id)
    order = {"name": Product.name, "price_asc": Product.price, "price_desc": Product.price.desc()}[sort]
    query = query.order_by(order, Product.id).offset((page - 1) * page_size).limit(page_size)
    return [product_out(p) for p in db.scalars(query)]


@router.get("/products/{product_id}")
def product_detail(product_id: int, db: Session = Depends(get_db)):
    product = db.scalar(visible_products().where(Product.id == product_id))
    if product is None:
        raise HTTPException(404, "Product not found")
    return product_out(product)


@router.post("/orders", status_code=201)
def checkout(data: CheckoutIn, user: User = Depends(require_customer), db: Session = Depends(get_db)):
    order = place_order(db, user, data.items, data.address, data.phone, data.payment_method)
    return order_out(order)


@router.get("/orders")
def history(user: User = Depends(require_customer), db: Session = Depends(get_db)):
    query = select(Order).where(Order.customer_id == user.id).order_by(Order.id.desc())
    return [order_out(o) for o in db.scalars(query)]


@router.get("/orders/{order_id}")
def order_detail(order_id: int, user: User = Depends(require_customer), db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if order is None or order.customer_id != user.id:  # don't reveal other people's orders
        raise HTTPException(404, "Order not found")
    return order_out(order)
