import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from dategate.config import BatchConfig, Limits, load_config


@pytest.fixture
def input_config() -> dict[str, dict[str, object]]:
    return {
        "customers": {
            "delimiter": ";",
            "extra_columns": "reject",
            "columns": {"customer_id": "Código", "name": "Nome"},
        },
        "orders": {
            "delimiter": ",",
            "extra_columns": "preserve",
            "columns": {
                "order_id": "Pedido",
                "customer_id": "Cliente",
                "ordered_at": "Data",
                "amount": "Valor",
            },
            "date_format": "%d/%m/%Y",
            "decimal_separator": ",",
            "decimal_places": 2,
            "currency": "BRL",
        },
    }


def test_loads_explicit_inputs_and_default_limits(
    tmp_path: Path, input_config: dict[str, dict[str, object]]
) -> None:
    source = tmp_path / "regras.json"
    source.write_text(
        json.dumps({"rules_version": "1", **input_config}, ensure_ascii=False),
        encoding="utf-8",
    )

    config = load_config(source)

    assert config.customers.columns.customer_id == "Código"
    assert config.customers.columns.email is None
    assert config.customers.trim_whitespace is False
    assert config.customers.null_markers == ()
    assert config.orders.date_format == "%d/%m/%Y"
    assert config.orders.decimal_places == 2
    assert config.limits == Limits(
        max_bytes=5 * 1024 * 1024, max_records=10_000, max_columns=30
    )


def test_preserves_explicit_header_names_and_null_markers(
    input_config: dict[str, dict[str, object]],
) -> None:
    input_config["customers"].update(
        columns={"customer_id": "Código", "name": " Nome ", "email": "E-mail"},
        trim_whitespace=True,
        null_markers=["", "NULL"],
    )

    config = BatchConfig.model_validate_json(
        json.dumps({"rules_version": "1", **input_config})
    )

    assert config.customers.columns.model_dump() == {
        "customer_id": "Código",
        "name": " Nome ",
        "email": "E-mail",
    }
    assert config.customers.null_markers == ("", "NULL")


@pytest.mark.parametrize(
    ("section", "field", "value", "expected_location"),
    [
        ("batch", "rules_version", "  ", ("rules_version",)),
        ("batch", "unknown", True, ("unknown",)),
        ("batch", "limits", {"max_bytes": 0}, ("limits", "max_bytes")),
        ("batch", "limits", {"max_records": "10"}, ("limits", "max_records")),
        ("batch", "limits", {"max_columns": -1}, ("limits", "max_columns")),
        ("customers", "delimiter", "::", ("customers", "delimiter")),
        ("customers", "extra_columns", "ignore", ("customers", "extra_columns")),
        ("customers", "trim_whitespace", 1, ("customers", "trim_whitespace")),
        ("customers", "null_markers", ["NA", "NA"], ("customers",)),
        ("customers", "null_markers", [" NA "], ("customers",)),
        (
            "customers",
            "columns",
            {"name": "Nome"},
            ("customers", "columns", "customer_id"),
        ),
        (
            "customers",
            "columns",
            {"customer_id": "Id", "name": "  "},
            ("customers", "columns", "name"),
        ),
        (
            "customers",
            "columns",
            {"customer_id": "Id", "name": "Id"},
            ("customers", "columns"),
        ),
        ("orders", "date_format", "%d-%m-%y", ("orders", "date_format")),
        ("orders", "decimal_separator", "dot", ("orders", "decimal_separator")),
        ("orders", "decimal_places", 19, ("orders", "decimal_places")),
        ("orders", "currency", "brl", ("orders", "currency")),
    ],
)
def test_rejects_invalid_config_values(
    input_config: dict[str, dict[str, object]],
    section: str,
    field: str,
    value: object,
    expected_location: tuple[str, ...],
) -> None:
    batch: dict[str, object] = {"rules_version": "1", **input_config}
    input_config["customers"]["trim_whitespace"] = True
    target = batch if section == "batch" else input_config[section]
    target[field] = value

    with pytest.raises(ValidationError) as error:
        BatchConfig.model_validate_json(json.dumps(batch))

    assert error.value.errors()[0]["loc"] == expected_location
