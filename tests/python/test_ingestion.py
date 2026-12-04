from datetime import date
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import pytest

from dategate.config import load_config
from dategate.csv_reader import CsvInputError
from dategate.ingestion import ingest_batch

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "rules" / "customers-orders.v1.json"
CUSTOMERS = ROOT / "examples" / "valid" / "customers.csv"
ORDERS = ROOT / "examples" / "valid" / "orders.csv"


def test_ingests_synthetic_batch_with_auditable_values() -> None:
    batch = ingest_batch(CUSTOMERS, ORDERS, load_config(RULES))

    assert batch.rules_version == "customers-orders.v1"
    assert batch.currency == "BRL"
    assert batch.customers.filename == "customers.csv"
    assert batch.customers.sha256 == sha256(CUSTOMERS.read_bytes()).hexdigest()
    assert batch.customers.extra_headers == ("origem",)

    customer, next_customer = batch.customers.records
    assert (customer.index, customer.line_start, customer.line_end) == (1, 2, 3)
    assert (next_customer.index, next_customer.line_start, next_customer.line_end) == (
        2,
        4,
        4,
    )
    assert customer.original == {
        "id_cliente": " 0007 ",
        "nome": " Loja\nAurora ",
        "contato": "N/A",
        "origem": "cadastro",
    }
    assert customer.values.customer_id == "0007"
    assert customer.values.name == "Loja\nAurora"
    assert customer.values.email is None
    assert customer.issues == ()
    assert [
        (step.rule, step.field, step.before, step.after)
        for step in customer.transformations
    ] == [
        ("trim_whitespace", "customer_id", " 0007 ", "0007"),
        ("trim_whitespace", "name", " Loja\nAurora ", "Loja\nAurora"),
        ("null_marker", "email", "N/A", None),
    ]

    order, next_order = batch.orders.records
    assert order.values.order_id == "0010"
    assert order.values.customer_id == "0007"
    assert order.values.amount == Decimal("12.30")
    assert order.values.ordered_at == date(2026, 12, 4)
    assert next_order.values.ordered_at == date(2026, 4, 3)
    assert [
        (step.rule, step.field, step.before, step.after)
        for step in order.transformations
    ] == [
        ("normalize_date", "ordered_at", "04/12/2026", "2026-12-04"),
        ("normalize_decimal", "amount", "12,30", "12.30"),
    ]


def test_raises_input_error_for_changed_header() -> None:
    customers = ROOT / "examples" / "invalid-header" / "customers.csv"

    with pytest.raises(CsvInputError) as error:
        ingest_batch(customers, ORDERS, load_config(RULES))

    assert error.value.filename == customers.name
    assert error.value.code == "missing_columns"
    assert "nome" in str(error.value)


def test_raises_input_error_for_extra_column_when_configured(tmp_path: Path) -> None:
    orders = tmp_path / "extra.csv"
    orders.write_text("pedido;cliente;data;total;origem\n", encoding="utf-8")

    with pytest.raises(CsvInputError) as error:
        ingest_batch(CUSTOMERS, orders, load_config(RULES))

    assert error.value.filename == orders.name
    assert error.value.code == "extra_columns"
    assert "origem" in str(error.value)


def test_keeps_original_values_and_other_rows_after_conversion_errors() -> None:
    orders = ROOT / "examples" / "invalid-values" / "orders.csv"
    batch = ingest_batch(CUSTOMERS, orders, load_config(RULES))

    invalid, valid = batch.orders.records
    assert invalid.original["data"] == "31/02/2026"
    assert invalid.original["total"] == "10,999"
    assert invalid.values.ordered_at is None
    assert invalid.values.amount is None
    assert [(issue.code, issue.field) for issue in invalid.issues] == [
        ("invalid_date", "ordered_at"),
        ("invalid_decimal", "amount"),
    ]
    assert valid.issues == ()
    assert valid.values.amount == Decimal("2.00")


def test_raises_input_error_for_unreadable_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.csv"

    with pytest.raises(CsvInputError) as error:
        ingest_batch(missing, ORDERS, load_config(RULES))

    assert error.value.filename == missing.name
    assert error.value.code == "unreadable_file"
