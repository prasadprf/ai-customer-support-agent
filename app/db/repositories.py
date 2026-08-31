from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import FAQ, Customer, Order, Product, SupportTicket


class CustomerRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, customer_id: int) -> Customer | None:
        return self.session.get(Customer, customer_id)

    def list(self) -> list[Customer]:
        return list(self.session.scalars(select(Customer).order_by(Customer.id)).all())

    def get_by_email(self, email: str) -> Customer | None:
        return self.session.scalar(select(Customer).where(Customer.email == email))


class ProductRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, product_id: int) -> Product | None:
        return self.session.get(Product, product_id)

    def list(self) -> list[Product]:
        return list(self.session.scalars(select(Product).order_by(Product.id)).all())

    def search(self, query: str) -> list[Product]:
        pattern = f"%{query}%"
        return list(
            self.session.scalars(
                select(Product).where(Product.name.ilike(pattern)).order_by(Product.id)
            ).all()
        )


class OrderRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, order_id: int) -> Order | None:
        return self.session.scalar(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.id == order_id)
        )

    def list_for_customer(self, customer_id: int) -> list[Order]:
        return list(
            self.session.scalars(
                select(Order)
                .options(selectinload(Order.items))
                .where(Order.customer_id == customer_id)
                .order_by(Order.created_at.desc())
            ).all()
        )

    def list_all(self) -> list[Order]:
        return list(
            self.session.scalars(
                select(Order).options(selectinload(Order.items)).order_by(Order.id)
            ).all()
        )


class TicketRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, ticket_id: int) -> SupportTicket | None:
        return self.session.get(SupportTicket, ticket_id)

    def list_for_customer(self, customer_id: int) -> list[SupportTicket]:
        return list(
            self.session.scalars(
                select(SupportTicket)
                .where(SupportTicket.customer_id == customer_id)
                .order_by(SupportTicket.created_at.desc())
            ).all()
        )

    def list_all(self) -> list[SupportTicket]:
        return list(self.session.scalars(select(SupportTicket).order_by(SupportTicket.id)).all())

    def create(
        self,
        customer_id: int,
        subject: str,
        description: str,
        priority: str = "medium",
        status: str = "open",
    ) -> SupportTicket:
        ticket = SupportTicket(
            customer_id=customer_id,
            subject=subject,
            description=description,
            priority=priority,
            status=status,
            created_at=datetime.now(UTC),
        )
        self.session.add(ticket)
        self.session.commit()
        self.session.refresh(ticket)
        return ticket


class FAQRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def search(self, query: str) -> list[FAQ]:
        pattern = f"%{query}%"
        rows = list(
            self.session.scalars(
                select(FAQ).where(
                    FAQ.question.ilike(pattern)
                    | FAQ.answer.ilike(pattern)
                    | FAQ.category.ilike(pattern)
                )
            ).all()
        )
        if rows:
            return rows
        tokens = [t for t in query.lower().split() if len(t) > 2]
        if not tokens:
            return []
        all_faqs = list(self.session.scalars(select(FAQ)).all())
        scored: list[tuple[int, FAQ]] = []
        for faq in all_faqs:
            hay = f"{faq.question} {faq.answer} {faq.category}".lower()
            score = sum(1 for t in tokens if t in hay)
            if score:
                scored.append((score, faq))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [faq for _, faq in scored[:5]]
