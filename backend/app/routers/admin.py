from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Category, Order, Product, RefreshRun, Vendor
from ..pipeline.runner import refresh_all
from ..schemas import CategoryIn, VendorDecisionIn, order_out, product_out, vendor_out
from ..security import require_admin
from ..services.orders import settle

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/vendors")
def vendors(db: Session = Depends(get_db)):
    return [
        vendor_out(v) | {"owner": v.user.name, "email": v.user.email}
        for v in db.scalars(select(Vendor).order_by(Vendor.id))
    ]


@router.patch("/vendors/{vendor_id}")
def decide_vendor(vendor_id: int, data: VendorDecisionIn, db: Session = Depends(get_db)):
    vendor = db.get(Vendor, vendor_id)
    if vendor is None:
        raise HTTPException(404, "Vendor not found")
    vendor.status = data.status
    if data.commission_percent is not None:
        vendor.commission_percent = data.commission_percent
    db.commit()
    return vendor_out(vendor)


@router.get("/products")
def all_products(db: Session = Depends(get_db)):
    return [product_out(p) for p in db.scalars(select(Product).order_by(Product.id))]


@router.patch("/products/{product_id}")
def set_product_active(product_id: int, active: bool, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    product.is_active = active
    db.commit()
    return product_out(product)


def ensure_unique_category(db: Session, name: str, ignore_id: int | None = None):
    found = db.scalar(select(Category).where(func.lower(Category.name) == name.lower()))
    if found and found.id != ignore_id:
        raise HTTPException(409, "Category already exists")


@router.post("/categories", status_code=201)
def add_category(data: CategoryIn, db: Session = Depends(get_db)):
    ensure_unique_category(db, data.name)
    category = Category(name=data.name)
    db.add(category)
    db.commit()
    return {"id": category.id, "name": category.name}


@router.put("/categories/{category_id}")
def rename_category(category_id: int, data: CategoryIn, db: Session = Depends(get_db)):
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(404, "Category not found")
    ensure_unique_category(db, data.name, category_id)
    category.name = data.name
    db.commit()
    return {"id": category.id, "name": category.name}


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: int, db: Session = Depends(get_db)):
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(404, "Category not found")
    if db.scalar(select(func.count()).select_from(Product).where(Product.category_id == category_id)):
        raise HTTPException(409, "Category still has products")
    db.delete(category)
    db.commit()


@router.get("/orders")
def all_orders(db: Session = Depends(get_db)):
    query = select(Order).order_by(Order.id.desc())
    return [order_out(o, include_commission=True, include_customer=True) for o in db.scalars(query)]


@router.post("/settlements/{commission_id}")
def settle_payout(commission_id: int, db: Session = Depends(get_db)):
    commission = settle(db, commission_id)
    return {"id": commission.id, "status": commission.status, "vendor_payout": float(commission.vendor_payout)}


@router.post("/refresh-prices")
def refresh_prices(db: Session = Depends(get_db)):
    return refresh_all(db)


@router.get("/refresh-runs")
def refresh_runs(db: Session = Depends(get_db)):
    query = select(RefreshRun).order_by(RefreshRun.id.desc()).limit(20)
    return [
        {
            "platform": r.platform_code,
            "source": r.source,
            "status": r.status,
            "listings": r.listings,
            "error": r.error,
            "finished_at": r.finished_at.isoformat(),
        }
        for r in db.scalars(query)
    ]
