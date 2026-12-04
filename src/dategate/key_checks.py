"""Regras de unicidade e referência do lote em DuckDB."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import duckdb

type KeyIssueCode = Literal[
    "duplicate_customer_id",
    "duplicate_order_id",
    "customer_not_found",
    "customer_duplicated",
    "customer_invalid",
]


@dataclass(frozen=True, slots=True)
class CustomerKey:
    index: int
    customer_id: str | None
    valid: bool


@dataclass(frozen=True, slots=True)
class OrderKey:
    index: int
    order_id: str | None
    customer_id: str | None


@dataclass(frozen=True, slots=True)
class KeyIssue:
    dataset: Literal["customers", "orders"]
    field: Literal["customer_id", "order_id"]
    index: int
    code: KeyIssueCode
    related_customer_index: int | None = None


_KEY_ISSUES_SQL = """
    WITH customer_keys AS (
        SELECT customer_id, COUNT(*) AS occurrences, MIN(record_index) AS first_index,
               BOOL_AND(valid) AS all_valid
        FROM customers
        WHERE customer_id IS NOT NULL
        GROUP BY customer_id
    ), duplicate_order_keys AS (
        SELECT order_id
        FROM orders
        WHERE order_id IS NOT NULL
        GROUP BY order_id
        HAVING COUNT(*) > 1
    ), customer_references AS (
        SELECT orders.record_index, customer_keys.first_index,
               CASE
                   WHEN customer_keys.occurrences IS NULL THEN 'customer_not_found'
                   WHEN customer_keys.occurrences > 1 THEN 'customer_duplicated'
                   WHEN NOT customer_keys.all_valid THEN 'customer_invalid'
               END AS issue_code
        FROM orders
        LEFT JOIN customer_keys USING (customer_id)
        WHERE orders.customer_id IS NOT NULL
    )
    SELECT 'customers' AS dataset, 'customer_id' AS field, customers.record_index,
           'duplicate_customer_id' AS code, NULL AS related_customer_index
    FROM customers
    JOIN customer_keys USING (customer_id)
    WHERE customer_keys.occurrences > 1

    UNION ALL

    SELECT 'orders', 'order_id', orders.record_index, 'duplicate_order_id', NULL
    FROM orders
    JOIN duplicate_order_keys USING (order_id)

    UNION ALL

    SELECT 'orders', 'customer_id', record_index, issue_code, first_index
    FROM customer_references
    WHERE issue_code IS NOT NULL

    ORDER BY dataset, record_index, field, code
"""


def _present_key(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    return value


def find_key_issues(
    customers: Sequence[CustomerKey], orders: Sequence[OrderKey]
) -> tuple[KeyIssue, ...]:
    """Verifica chaves e aponta para a primeira origem de uma referência inválida."""
    with duckdb.connect(":memory:") as database:
        database.execute(
            "CREATE TABLE customers (record_index BIGINT, customer_id VARCHAR, valid BOOLEAN)"
        )
        database.execute(
            "CREATE TABLE orders (record_index BIGINT, order_id VARCHAR, customer_id VARCHAR)"
        )
        with database.appender("customers") as appender:
            appender.append_rows(
                (customer.index, _present_key(customer.customer_id), customer.valid)
                for customer in customers
            )
        with database.appender("orders") as appender:
            appender.append_rows(
                (
                    order.index,
                    _present_key(order.order_id),
                    _present_key(order.customer_id),
                )
                for order in orders
            )
        rows = database.execute(_KEY_ISSUES_SQL).fetchall()

    return tuple(
        KeyIssue(dataset, field, index, code, related_index)
        for dataset, field, index, code, related_index in rows
    )
