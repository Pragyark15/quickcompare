from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Category, Inventory, Product, Vendor, VendorOrder
from ..schemas import ProductIn, StatusIn, product_out, vendor_order_out
from ..security import require_approved_vendor, require_vendor
from ..services.orders import change_status

router = APIRouter(prefix="/api/vendor", tags=["vendor"])


def own_product(db: Session, vendor: Vendor, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or product.vendor_id != vendor.id or not product.is_active:
        raise HTTPException(404, "Product not found")
    return product


def check_category(db: Session, category_id: int):
    if db.get(Category, category_id) is None:
        raise HTTPException(400, "Unknown category")


@router.get("/products")
def my_products(vendor: Vendor = Depends(require_approved_vendor), db: Session = Depends(get_db)):
    query = select(Product).where(Product.vendor_id == vendor.id, Product.is_active).order_by(Product.id)
    return [product_out(p) for p in db.scalars(query)]


@router.post("/products", status_code=201)
def add_product(data: ProductIn, vendor: Vendor = Depends(require_approved_vendor), db: Session = Depends(get_db)):
    check_category(db, data.category_id)
    product = Product(vendor_id=vendor.id, **data.model_dump(exclude={"quantity"}))
    product.inventory = Inventory(quantity=data.quantity)
    db.add(product)
    db.commit()
    db.refresh(product)
    return product_out(product)


@router.put("/products/{product_id}")
def edit_product(
    product_id: int,
    data: ProductIn,
    vendor: Vendor = Depends(require_approved_vendor),
    db: Session = Depends(get_db),
):
    product = own_product(db, vendor, product_id)
    check_category(db, data.category_id)
    for key, value in data.model_dump(exclude={"quantity"}).items():
        setattr(product, key, value)
    product.inventory.quantity = data.quantity
    db.commit()
    db.refresh(product)
    return product_out(product)


@router.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, vendor: Vendor = Depends(require_approved_vendor), db: Session = Depends(get_db)):
    # Soft delete: old orders still point at this row.
    own_product(db, vendor, product_id).is_active = False
    db.commit()


# Orders use require_vendor: a store rejected later must still finish orders it already took.
@router.get("/orders")
def my_orders(vendor: Vendor = Depends(require_vendor), db: Session = Depends(get_db)):
    query = select(VendorOrder).where(VendorOrder.vendor_id == vendor.id).order_by(VendorOrder.id.desc())
    return [vendor_order_out(vo, include_customer=True, include_commission=True) for vo in db.scalars(query)]


@router.patch("/orders/{vendor_order_id}")
def update_status(
    vendor_order_id: int,
    data: StatusIn,
    vendor: Vendor = Depends(require_vendor),
    db: Session = Depends(get_db),
):
    vendor_order = db.get(VendorOrder, vendor_order_id)
    if vendor_order is None or vendor_order.vendor_id != vendor.id:
        raise HTTPException(404, "Order not found")
    vendor_order = change_status(db, vendor_order, data.status)
    return vendor_order_out(vendor_order, include_customer=True, include_commission=True)
