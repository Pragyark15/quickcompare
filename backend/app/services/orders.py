"""Checkout, vendor-wise order splitting, commission, status flow and settlement."""
import uuid
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..database import utcnow
from ..models import Commission, Inventory, Order, OrderItem, Payment, Product, User, VendorOrder

# Allowed status moves. Anything else is rejected.
TRANSITIONS = {
    "placed": {"accepted", "cancelled"},
    "accepted": {"packed", "cancelled"},
    "packed": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


def commission_for(gross: Decimal, percent: Decimal) -> tuple[Decimal, Decimal]:
    amount = (gross * percent / Decimal("100")).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return amount, gross - amount


def place_order(db: Session, customer: User, items, address: str, phone: str, method: str) -> Order:
    """Everything happens in one transaction: if any line fails, nothing is saved."""
    quantities: dict[int, int] = defaultdict(int)
    for line in items:
        quantities[line.product_id] += line.quantity

    products = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_(quantities)))}
    by_vendor: dict[int, list[tuple[Product, int]]] = defaultdict(list)

    # Sorted ids give a fixed row-lock order, which avoids deadlocks between checkouts.
    for product_id in sorted(quantities):
        quantity = quantities[product_id]
        product = products.get(product_id)
        if product is None or not product.is_active or product.vendor.status != "approved":
            db.rollback()
            raise HTTPException(400, f"Product {product_id} is not available")
        # Atomic check-and-decrement: two buyers can never take the same last unit.
        taken = db.execute(
            update(Inventory)
            .where(Inventory.product_id == product_id, Inventory.quantity >= quantity)
            .values(quantity=Inventory.quantity - quantity)
        )
        if taken.rowcount != 1:
            name = product.name
            db.rollback()
            raise HTTPException(409, f"Not enough stock for {name}")
        by_vendor[product.vendor_id].append((product, quantity))

    total = sum((p.price * q for lines in by_vendor.values() for p, q in lines), Decimal("0"))
    order = Order(customer_id=customer.id, total=total, address=address, phone=phone)
    order.payment = Payment(
        method=method,
        amount=total,
        status="paid" if method == "mock_online" else "pending",
        reference=f"MOCK-{uuid.uuid4().hex[:16].upper()}",
    )
    for vendor_id, lines in by_vendor.items():
        vendor = lines[0][0].vendor
        subtotal = sum((p.price * q for p, q in lines), Decimal("0"))
        amount, payout = commission_for(subtotal, vendor.commission_percent)
        vendor_order = VendorOrder(vendor_id=vendor_id, subtotal=subtotal)
        vendor_order.items = [
            OrderItem(product_id=p.id, product_name=p.name, unit_price=p.price, quantity=q) for p, q in lines
        ]
        vendor_order.commission = Commission(
            percent=vendor.commission_percent, gross=subtotal, commission_amount=amount, vendor_payout=payout
        )
        order.vendor_orders.append(vendor_order)
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def change_status(db: Session, vendor_order: VendorOrder, new_status: str) -> VendorOrder:
    old = vendor_order.status
    if new_status not in TRANSITIONS[old]:
        raise HTTPException(409, f"Cannot move an order from {old} to {new_status}")
    # Conditional update: a double click or parallel request cannot restock twice.
    moved = db.execute(
        update(VendorOrder)
        .where(VendorOrder.id == vendor_order.id, VendorOrder.status == old)
        .values(status=new_status, updated_at=utcnow())
    )
    if moved.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Order was updated by someone else; refresh and retry")

    # Lock the parent order so sibling vendor updates apply to the payment one at a time.
    db.execute(select(Order.id).where(Order.id == vendor_order.order_id).with_for_update())
    db.expire_all()
    order = vendor_order.order
    payment = order.payment

    if new_status == "cancelled":
        for item in vendor_order.items:
            db.execute(
                update(Inventory)
                .where(Inventory.product_id == item.product_id)
                .values(quantity=Inventory.quantity + item.quantity)
            )
        vendor_order.commission.status = "void"
        if payment.status == "paid":
            payment.refunded_amount += vendor_order.subtotal
        else:
            payment.amount -= vendor_order.subtotal  # collect less cash on delivery
    elif new_status == "delivered":
        vendor_order.commission.status = "eligible"

    statuses = {vo.status for vo in order.vendor_orders}
    if payment.status == "paid" and payment.refunded_amount >= payment.amount:
        payment.status = "refunded"
    elif payment.status == "pending":
        if statuses == {"cancelled"}:
            payment.status = "cancelled"
        elif statuses <= {"delivered", "cancelled"}:
            payment.status = "paid"  # all cash for delivered parcels has been collected

    db.commit()
    db.refresh(vendor_order)
    return vendor_order


def settle(db: Session, commission_id: int) -> Commission:
    """Mark the vendor payout as paid. Only delivered orders, and only once."""
    done = db.execute(
        update(Commission)
        .where(Commission.id == commission_id, Commission.status == "eligible")
        .values(status="settled", settled_at=utcnow())
    )
    if done.rowcount != 1:
        db.rollback()
        if db.get(Commission, commission_id) is None:
            raise HTTPException(404, "Settlement not found")
        raise HTTPException(409, "Only delivered, unsettled orders can be settled")
    db.commit()
    return db.get(Commission, commission_id)
