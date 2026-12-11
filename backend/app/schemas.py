"""Request validation (Pydantic) and response shaping."""
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator, model_validator

Text120 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Price = Annotated[Decimal, Field(gt=0, le=1_000_000, decimal_places=2)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterIn(Input):
    name: Text120
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: Literal["customer", "vendor"] = "customer"  # admins cannot self-register
    store_name: Text120 | None = None

    @model_validator(mode="after")
    def vendor_needs_store(self):
        if self.role == "vendor" and not self.store_name:
            raise ValueError("store_name is required for vendors")
        return self


class LoginIn(Input):
    email: EmailStr
    password: str = Field(max_length=200)


class ProductIn(Input):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    description: str = Field("", max_length=2000)
    category_id: int
    price: Price
    quantity: int = Field(ge=0, le=100_000)
    image_url: str = Field("", max_length=500)

    @field_validator("image_url")
    @classmethod
    def safe_url(cls, value: str) -> str:
        if value and not value.startswith(("https://", "http://", "/images/")):
            raise ValueError("image_url must start with https://, http:// or /images/")
        return value


class CategoryIn(Input):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]


class CartLine(Input):
    product_id: int
    quantity: int = Field(ge=1, le=50)


class CheckoutIn(Input):
    items: list[CartLine] = Field(min_length=1, max_length=50)
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=500)]
    phone: Annotated[str, StringConstraints(pattern=r"^[6-9]\d{9}$")]
    payment_method: Literal["cod", "mock_online"] = "cod"


class StatusIn(Input):
    status: Literal["accepted", "packed", "shipped", "delivered", "cancelled"]


class VendorDecisionIn(Input):
    status: Literal["approved", "rejected"]
    commission_percent: Decimal | None = Field(None, ge=0, le=50, decimal_places=2)


class BasketLine(Input):
    catalog_product_id: int
    quantity: int = Field(1, ge=1, le=50)


class BasketIn(Input):
    items: list[BasketLine] = Field(min_length=1, max_length=50)


# ---------- response serializers ----------


def money(value) -> float | None:
    return None if value is None else float(value)


def user_out(user) -> dict:
    data = {"id": user.id, "name": user.name, "email": user.email, "role": user.role}
    if user.vendor:
        data["vendor"] = vendor_out(user.vendor)
    return data


def vendor_out(v) -> dict:
    return {
        "id": v.id,
        "store_name": v.store_name,
        "status": v.status,
        "commission_percent": money(v.commission_percent),
    }


def product_out(p) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description,
        "price": money(p.price),
        "image_url": p.image_url,
        "category_id": p.category_id,
        "category": p.category.name,
        "vendor_id": p.vendor_id,
        "vendor": p.vendor.store_name,
        "quantity": p.inventory.quantity,
        "is_active": p.is_active,
    }


def vendor_order_out(vo, *, include_commission: bool = False, include_customer: bool = False) -> dict:
    data = {
        "id": vo.id,
        "order_id": vo.order_id,
        "vendor": vo.vendor.store_name,
        "status": vo.status,
        "subtotal": money(vo.subtotal),
        "created_at": vo.order.created_at.isoformat(),
        "items": [
            {"product_id": i.product_id, "name": i.product_name, "unit_price": money(i.unit_price), "quantity": i.quantity}
            for i in vo.items
        ],
    }
    if include_customer:
        data["customer"] = {"name": vo.order.customer.name, "address": vo.order.address, "phone": vo.order.phone}
        data["payment_method"] = vo.order.payment.method
    if include_commission:
        c = vo.commission
        data["commission"] = {
            "id": c.id,
            "percent": money(c.percent),
            "amount": money(c.commission_amount),
            "vendor_payout": money(c.vendor_payout),
            "status": c.status,
        }
    return data


def order_out(order, **kwargs) -> dict:
    statuses = {vo.status for vo in order.vendor_orders}
    if len(statuses) == 1:
        status = statuses.pop()
    elif statuses <= {"delivered", "cancelled"}:
        status = "partially delivered"
    else:
        status = "in progress"
    return {
        "id": order.id,
        "total": money(order.total),
        "status": status,
        "address": order.address,
        "created_at": order.created_at.isoformat(),
        "payment": {
            "method": order.payment.method,
            "status": order.payment.status,
            "reference": order.payment.reference,
            "refunded": money(order.payment.refunded_amount),
        },
        "vendor_orders": [vendor_order_out(vo, **kwargs) for vo in order.vendor_orders],
    }
