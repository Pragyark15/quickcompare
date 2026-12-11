"""Demo data: 1 admin, 1 customer, 2 approved vendors, 1 pending vendor, 10 products."""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Category, Inventory, Platform, Product, ProductPrice, User, Vendor
from .pipeline.runner import refresh_all
from .security import hash_password

PASSWORD = "Demo@12345"  # demo accounts only; seeding is refused in production


def ensure_platforms(db: Session):
    # name, delivery fee, free above, minutes (sample values, not the platforms' real policy)
    defaults = {
        "blinkit": ("Blinkit", 25, 199, 10),
        "zepto": ("Zepto", 30, 249, 12),
        "instamart": ("Swiggy Instamart", 20, 299, 18),
    }
    have = set(db.scalars(select(Platform.code)))
    for code, (name, fee, free_above, eta) in defaults.items():
        if code not in have:
            db.add(Platform(code=code, name=name, delivery_fee=fee, free_delivery_above=free_above, eta_minutes=eta))
    db.commit()


def seed(db: Session):
    ensure_platforms(db)
    if not db.scalar(select(ProductPrice.id).limit(1)):
        refresh_all(db)
    if db.scalar(select(User.id).limit(1)):
        return

    def user(email, name, role):
        return User(email=email, name=name, role=role, password_hash=hash_password(PASSWORD))

    db.add_all([user("admin@example.com", "Admin", "admin"), user("customer@example.com", "Asha Customer", "customer")])
    categories = {n: Category(name=n) for n in ("Dairy", "Staples", "Snacks", "Fruits & Vegetables")}
    db.add_all(categories.values())

    stores = [
        ("vendor1@example.com", "Ravi", "Davangere Fresh Mart", "approved", Decimal("10")),
        ("vendor2@example.com", "Meena", "Karnataka Grocers", "approved", Decimal("8")),
        ("vendor3@example.com", "Kiran", "New Corner Store", "pending", Decimal("10")),
    ]
    vendors = []
    for email, owner, store, status, percent in stores:
        account = user(email, owner, "vendor")
        account.vendor = Vendor(store_name=store, status=status, commission_percent=percent)
        db.add(account)
        vendors.append(account.vendor)

    products = [
        (0, "Dairy", "Amul Milk 500ml", 33, 40, "milk"),
        (0, "Dairy", "Curd 400g", 35, 25, "generic"),
        (0, "Staples", "Tata Salt 1kg", 27, 60, "salt"),
        (0, "Fruits & Vegetables", "Tomato 1kg", 40, 30, "generic"),
        (0, "Snacks", "Maggi 70g", 14, 100, "noodles"),
        (1, "Staples", "Aashirvaad Atta 5kg", 262, 20, "atta"),
        (1, "Staples", "Fortune Oil 1L", 147, 35, "oil"),
        (1, "Staples", "Sona Masuri Rice 5kg", 340, 15, "generic"),
        (1, "Snacks", "Groundnut Chikki 200g", 60, 0, "generic"),
        (1, "Fruits & Vegetables", "Onion 1kg", 35, 50, "generic"),
    ]
    for vendor_index, category, name, price, stock, image in products:
        vendor = vendors[vendor_index]
        db.add(Product(vendor=vendor, category=categories[category], name=name, price=price,
                       description=f"{name} sold and shipped by {vendor.store_name}.",
                       image_url=f"/images/{image}.svg", inventory=Inventory(quantity=stock)))
    db.commit()
