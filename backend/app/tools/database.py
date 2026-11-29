import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from langsmith import traceable
from sqlalchemy import text

from app.db.session import session_scope

OVERDUE_INVOICE_SQL = """
SELECT
    c.id AS customer_id,
    c.name AS customer_name,
    c.email,
    c.preferred_channel,
    i.invoice_number,
    i.amount,
    i.due_date
FROM customers AS c
JOIN invoices AS i ON i.customer_id = c.id
WHERE i.status = 'overdue' AND i.due_date < CURRENT_DATE
ORDER BY i.due_date ASC
"""

FORBIDDEN_SQL = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|create|grant|revoke|copy|call|execute|merge|vacuum|analyze|refresh|set|show)\b",
    re.IGNORECASE,
)


class UnsafeQueryError(ValueError):
    pass


def validate_read_only_sql(query: str) -> str:
    normalized = query.strip().rstrip(";")
    if not normalized.lower().startswith("select"):
        raise UnsafeQueryError("Only SELECT queries are allowed")
    if FORBIDDEN_SQL.search(normalized) or ";" in normalized:
        raise UnsafeQueryError("Query contains a forbidden SQL operation")
    if re.search(
        r"\b(pg_catalog|information_schema|pg_|dblink|lo_import|lo_export)\b",
        normalized,
        re.IGNORECASE,
    ):
        raise UnsafeQueryError("Query references a forbidden database object")
    referenced = set(re.findall(r"\b(?:from|join)\s+([a-z_][a-z0-9_]*)", normalized, re.IGNORECASE))
    allowed = {"customers", "invoices", "orders", "tickets", "employees"}
    if not referenced or not referenced.issubset(allowed):
        raise UnsafeQueryError("Query may only use approved business tables")
    return normalized


BUSINESS_SCHEMA = """
customers(id, name, email, preferred_channel)
invoices(id, customer_id, invoice_number, amount, due_date, status)
orders(id, customer_id, order_number, order_date, total_amount, status)
tickets(id, customer_id, subject, priority, status, created_at)
employees(id, name, department, role, active)
Relationships: invoices.customer_id, orders.customer_id, and tickets.customer_id
reference customers.id.
""".strip()


@traceable(name="tool.database.read_only_sql", run_type="tool")
def execute_read_only_sql(query: str, max_rows: int = 100) -> list[dict[str, Any]]:
    safe_query = validate_read_only_sql(query)
    with session_scope() as session:
        connection = session.connection()
        connection.execute(text("SET TRANSACTION READ ONLY"))
        connection.execute(text("SET LOCAL statement_timeout = '5000ms'"))
        rows = connection.execute(text(safe_query)).mappings().fetchmany(max_rows + 1)
    if len(rows) > max_rows:
        raise UnsafeQueryError(f"Query returned more than {max_rows} rows")
    return [{key: serialize_value(value) for key, value in row.items()} for row in rows]


def serialize_value(value: Any) -> Any:
    if isinstance(value, (date,)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


@dataclass(frozen=True)
class OverdueInvoice:
    customer_id: int
    customer_name: str
    email: str
    preferred_channel: str
    invoice_number: str
    amount: float
    due_date: date


def find_overdue_invoices() -> list[OverdueInvoice]:
    query = validate_read_only_sql(OVERDUE_INVOICE_SQL)
    with session_scope() as session:
        rows = session.execute(text(query)).mappings().all()
    return [
        OverdueInvoice(
            customer_id=row["customer_id"],
            customer_name=row["customer_name"],
            email=row["email"],
            preferred_channel=row["preferred_channel"],
            invoice_number=row["invoice_number"],
            amount=float(row["amount"]),
            due_date=row["due_date"],
        )
        for row in rows
    ]
