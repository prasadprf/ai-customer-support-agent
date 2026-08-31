from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import FAQ, Customer, Order, OrderItem, Product, SupportTicket


def seed_if_empty(session: Session) -> None:
    count = session.scalar(select(func.count()).select_from(Customer)) or 0
    if count:
        return
    seed_database(session)


def seed_database(session: Session) -> None:
    now = datetime.now(UTC)

    alice = Customer(name="Alice Anderson", email="alice@example.com", created_at=now)
    bob = Customer(name="Bob Brown", email="bob@example.com", created_at=now)
    session.add_all([alice, bob])
    session.flush()

    headphones = Product(name="Wireless Headphones", price=Decimal("79.99"), stock=15)
    cable = Product(name="USB-C Cable", price=Decimal("12.99"), stock=0)
    stand = Product(name="Laptop Stand", price=Decimal("45.00"), stock=8)
    session.add_all([headphones, cable, stand])
    session.flush()

    cancellable = Order(
        customer_id=alice.id,
        status="pending",
        total=Decimal("79.99"),
        created_at=now,
    )
    too_old = Order(
        customer_id=alice.id,
        status="shipped",
        total=Decimal("45.00"),
        created_at=now - timedelta(days=30),
    )
    bobs_order = Order(
        customer_id=bob.id,
        status="processing",
        total=Decimal("12.99"),
        created_at=now,
    )
    session.add_all([cancellable, too_old, bobs_order])
    session.flush()

    session.add_all(
        [
            OrderItem(order_id=cancellable.id, product_id=headphones.id, quantity=1),
            OrderItem(order_id=too_old.id, product_id=stand.id, quantity=1),
            OrderItem(order_id=bobs_order.id, product_id=cable.id, quantity=1),
        ]
    )

    session.add(
        SupportTicket(
            customer_id=alice.id,
            subject="Question about headphones",
            description="Do the wireless headphones come with a case?",
            status="open",
            priority="low",
            created_at=now,
        )
    )

    session.add_all(
        [
            FAQ(
                question="What is your shipping policy?",
                answer=(
                    "Standard shipping takes 3-5 business days. Expedited shipping takes 1-2 "
                    "business days. Orders ship from our warehouse on weekdays."
                ),
                category="shipping",
            ),
            FAQ(
                question="What is your return policy?",
                answer=(
                    "You may return unused items within 30 days of delivery for a full refund. "
                    "Opened electronics may be returned within 14 days."
                ),
                category="returns",
            ),
            FAQ(
                question="How do I cancel an order?",
                answer=(
                    "Orders can be cancelled within 24 hours of placement if they have not "
                    "shipped. Ask the support agent to cancel an eligible order."
                ),
                category="orders",
            ),
            FAQ(
                question="What is the warranty?",
                answer="Electronics include a 12-month manufacturer warranty covering defects.",
                category="warranty",
            ),
        ]
    )
    session.commit()
