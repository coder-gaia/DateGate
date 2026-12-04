import csv
from hashlib import sha256
from pathlib import Path

import pytest

from dategate.config import load_config
from dategate.csv_reader import CsvInputError
from dategate.report import FileSummary, SourceLocation, report_json
from dategate.validation import validate_batch

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "rules" / "customers-orders.v1.json"
CUSTOMERS = ROOT / "examples" / "valid" / "customers.csv"
ORDERS = ROOT / "examples" / "valid" / "orders.csv"


def _write(path: Path, *rows: tuple[str, ...]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream, delimiter=";", lineterminator="\n").writerows(rows)
    return path


def test_reports_keys_fields_and_origin_without_double_counting_records(
    tmp_path: Path,
) -> None:
    customers = _write(
        tmp_path / "clientes.csv",
        ("id_cliente", "nome", "contato"),
        (" 0007 ", "Loja\nAurora", "compras+loja@example.invalid"),
        ("0042", "Oficina Nuvem", ""),
        ("0042", "", ""),
        ("0099", "Casa do Lago", "contato@invalido"),
        ("   ", "Identificador em branco", ""),
        ("0050", "Papelaria Horizonte", ""),
    )
    orders = _write(
        tmp_path / "pedidos.csv",
        ("pedido", "cliente", "data", "total"),
        (" 0010 ", " 0007 ", "04/12/2026", "012,30"),
        ("0005", "0042", "31/02/2026", "10,999"),
        ("0005", "0099", "04/12/2026", "-2,10"),
        ("0006", "7", "04/12/2026", "0"),
        ("", "", "04/12/2026", ""),
        ("0007", "0007", "04/12/2026", "0"),
    )

    report = validate_batch(customers, orders, load_config(RULES))

    customer_file, order_file = report.files
    assert customer_file.dataset == "customers"
    assert order_file.dataset == "orders"
    assert customer_file.summary == FileSummary(
        total=6, accepted=2, rejected=4, warnings=2
    )
    assert order_file.summary == FileSummary(
        total=6, accepted=2, rejected=4, warnings=2
    )
    assert [row.index for row in customer_file.records if row.status == "accepted"] == [
        1,
        6,
    ]
    assert [row.index for row in order_file.records if row.status == "accepted"] == [
        1,
        6,
    ]
    assert customer_file.sha256 == sha256(customers.read_bytes()).hexdigest()
    assert order_file.filename == "pedidos.csv"
    assert order_file.records[0].normalized == {
        "order_id": "0010",
        "customer_id": "0007",
        "ordered_at": "2026-12-04",
        "amount": "12.30",
    }
    assert order_file.records[0].original["total"] == "012,30"
    assert [step.field for step in order_file.records[0].transformations] == [
        "order_id",
        "customer_id",
        "ordered_at",
        "amount",
    ]

    issues = {
        (i.location.dataset, i.location.record_index, i.field, i.code): i
        for i in report.issues
    }
    assert list(issues) == sorted(issues)
    warning = issues["customers", 1, "customer_id", "identifier_whitespace_normalized"]
    assert warning.severity == "warning"
    assert warning.location == SourceLocation(
        dataset="customers", record_index=1, line_start=2, line_end=3
    )
    assert (warning.source_column, warning.original_value) == ("id_cliente", " 0007 ")

    assert {
        i.location.record_index
        for i in report.issues
        if i.code == "duplicate_customer_id"
    } == {2, 3}
    assert {
        i.location.record_index for i in report.issues if i.code == "duplicate_order_id"
    } == {2, 3}
    duplicate = issues["orders", 2, "customer_id", "customer_duplicated"]
    invalid = issues["orders", 3, "customer_id", "customer_invalid"]
    missing = issues["orders", 4, "customer_id", "customer_not_found"]
    assert duplicate.related == (
        SourceLocation(dataset="customers", record_index=2, line_start=4, line_end=4),
    )
    assert invalid.related == (
        SourceLocation(dataset="customers", record_index=4, line_start=6, line_end=6),
    )
    assert missing.related == ()
    assert missing.original_value == "7"

    assert {
        i.code
        for i in report.issues
        if i.location.dataset == "orders" and i.location.record_index == 2
    } == {
        "duplicate_order_id",
        "customer_duplicated",
        "invalid_date",
        "invalid_decimal",
    }
    assert ("orders", 3, "amount", "negative_amount") in issues
    assert ("customers", 4, "email", "invalid_email") in issues
    assert {
        i.field
        for i in report.issues
        if i.location.dataset == "orders" and i.location.record_index == 5
    } == {"order_id", "customer_id", "amount"}


def test_required_whitespace_is_rejected_without_normalization(tmp_path: Path) -> None:
    customers = _write(
        tmp_path / "clientes.csv",
        ("id_cliente", "nome", "contato"),
        ("   ", "Cliente Teste", ""),
        ("0042", "   ", ""),
    )
    orders = _write(
        tmp_path / "pedidos.csv",
        ("pedido", "cliente", "data", "total"),
        ("0001", "   ", "04/12/2026", "12,30"),
    )
    config = load_config(RULES)
    config = config.model_copy(
        update={
            "customers": config.customers.model_copy(update={"trim_whitespace": False}),
            "orders": config.orders.model_copy(update={"trim_whitespace": False}),
        }
    )

    report = validate_batch(customers, orders, config)

    assert [(i.field, i.code, i.original_value) for i in report.issues] == [
        ("customer_id", "required_field", "   "),
        ("name", "required_field", "   "),
        ("customer_id", "required_field", "   "),
    ]
    assert report.files[0].records[0].normalized["customer_id"] == "   "
    assert report.files[1].records[0].transformations[0].field == "ordered_at"


def test_report_content_and_identity_are_deterministic_across_directories(
    tmp_path: Path,
) -> None:
    new_customers = tmp_path / CUSTOMERS.name
    new_orders = tmp_path / ORDERS.name
    new_customers.write_bytes(CUSTOMERS.read_bytes())
    new_orders.write_bytes(ORDERS.read_bytes())
    config = load_config(RULES)

    original = validate_batch(CUSTOMERS, ORDERS, config)
    copied = validate_batch(new_customers, new_orders, config)

    assert report_json(original) == report_json(copied)
    assert original.report_id == copied.report_id
    assert original.files[0].summary.rejected == original.files[1].summary.rejected == 0

    renamed = new_orders.rename(tmp_path / "renamed.csv")
    assert (
        validate_batch(new_customers, renamed, config).report_id != original.report_id
    )

    new_orders.write_bytes(ORDERS.read_bytes().replace(b"12,30", b"13,30"))
    changed_input = validate_batch(new_customers, new_orders, config)
    assert changed_input.report_id != original.report_id
    assert changed_input.configuration_sha256 == original.configuration_sha256

    changed_config = config.model_copy(update={"rules_version": "customers-orders.v2"})
    changed_rules = validate_batch(CUSTOMERS, ORDERS, changed_config)
    assert changed_rules.report_id != original.report_id
    assert changed_rules.configuration_sha256 != original.configuration_sha256


def test_structural_failure_does_not_return_a_report() -> None:
    customers = ROOT / "examples" / "invalid-header" / "customers.csv"

    with pytest.raises(CsvInputError) as error:
        validate_batch(customers, ORDERS, load_config(RULES))

    assert error.value.code == "missing_columns"
