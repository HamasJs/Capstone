from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.db.models import Base, Customer, Employee, Invoice, Order, Ticket
from app.db.session import engine, session_scope


def initialize_database() -> None:
    Base.metadata.create_all(engine)
    with session_scope() as session:
        customers = session.scalars(select(Customer).order_by(Customer.id).limit(3)).all()
        if not customers:
            customers = [
                Customer(
                    name="Amal Trading",
                    email="accounts@amal.example",
                    preferred_channel="email",
                ),
                Customer(
                    name="Noura Retail",
                    email="finance@noura.example",
                    preferred_channel="email",
                ),
                Customer(
                    name="Riyadh Labs",
                    email="billing@riyadhlabs.example",
                    preferred_channel="email",
                ),
            ]
            session.add_all(customers)
            session.flush()
        today = date.today()
        if session.scalar(select(Invoice.id).limit(1)) is None:
            session.add_all(
                [
                    Invoice(
                        customer_id=customers[0].id,
                        invoice_number="INV-2026-001",
                        amount=Decimal("4250.00"),
                        due_date=today - timedelta(days=45),
                        status="overdue",
                    ),
                    Invoice(
                        customer_id=customers[1].id,
                        invoice_number="INV-2026-002",
                        amount=Decimal("1875.50"),
                        due_date=today - timedelta(days=14),
                        status="overdue",
                    ),
                    Invoice(
                        customer_id=customers[2].id,
                        invoice_number="INV-2026-003",
                        amount=Decimal("9200.00"),
                        due_date=today + timedelta(days=20),
                        status="open",
                    ),
                ]
            )
        if session.scalar(select(Order.id).limit(1)) is None:
            session.add_all(
                [
                    Order(
                        customer_id=customers[0].id,
                        order_number="ORD-1001",
                        order_date=today - timedelta(days=120),
                        total_amount=Decimal("4250.00"),
                        status="completed",
                    ),
                    Order(
                        customer_id=customers[1].id,
                        order_number="ORD-1002",
                        order_date=today - timedelta(days=30),
                        total_amount=Decimal("1875.50"),
                        status="completed",
                    ),
                    Order(
                        customer_id=customers[2].id,
                        order_number="ORD-1003",
                        order_date=today - timedelta(days=5),
                        total_amount=Decimal("9200.00"),
                        status="processing",
                    ),
                ]
            )
        if session.scalar(select(Ticket.id).limit(1)) is None:
            session.add_all(
                [
                    Ticket(
                        customer_id=customers[0].id,
                        subject="Invoice copy request",
                        priority="normal",
                        status="closed",
                    ),
                    Ticket(
                        customer_id=customers[1].id,
                        subject="Payment portal unavailable",
                        priority="high",
                        status="open",
                    ),
                ]
            )
        if session.scalar(select(Employee.id).limit(1)) is None:
            session.add_all(
                [
                    Employee(name="Sara Alqahtani", department="Finance", role="Finance Manager"),
                    Employee(name="Omar Hassan", department="Support", role="Support Specialist"),
                ]
            )
