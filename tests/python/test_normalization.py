from datetime import date
from decimal import Decimal, localcontext
from typing import Literal

import pytest

from dategate.config import CustomerColumns, CustomerInput, OrderColumns, OrderInput
from dategate.normalization import (
    CustomerValues,
    OrderValues,
    Transformation,
    normalize_customer,
    normalize_order,
)


def _order_input(
    *,
    date_format: Literal["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"] = "%Y-%m-%d",
    decimal_separator: Literal[".", ","] = ".",
    decimal_places: int = 2,
    trim_whitespace: bool = False,
    null_markers: tuple[str, ...] = (),
) -> OrderInput:
    return OrderInput(
        delimiter=";",
        extra_columns="reject",
        columns=OrderColumns(
            order_id="pedido", customer_id="cliente", ordered_at="data", amount="valor"
        ),
        date_format=date_format,
        decimal_separator=decimal_separator,
        decimal_places=decimal_places,
        currency="BRL",
        trim_whitespace=trim_whitespace,
        null_markers=null_markers,
    )


def _order_fields(
    ordered_at: str = "2024-02-29", amount: str = "123.45"
) -> dict[str, str]:
    return {
        "order_id": "0001",
        "customer_id": "0074",
        "ordered_at": ordered_at,
        "amount": amount,
    }


def test_customer_normalization_records_only_enabled_text_changes() -> None:
    config = CustomerInput(
        delimiter=",",
        extra_columns="reject",
        columns=CustomerColumns(customer_id="id", name="nome", email="email"),
        trim_whitespace=True,
        null_markers=("NULL",),
    )
    fields = {"customer_id": " 0042 ", "name": "Null", "email": "\tNULL "}

    result = normalize_customer(fields, config)

    assert result.values == CustomerValues("0042", "Null", None)
    assert result.transformations == (
        Transformation("trim_whitespace", "customer_id", " 0042 ", "0042"),
        Transformation("trim_whitespace", "email", "\tNULL ", "NULL"),
        Transformation("null_marker", "email", "NULL", None),
    )
    assert result.issues == ()
    assert fields == {"customer_id": " 0042 ", "name": "Null", "email": "\tNULL "}


def test_customer_preserves_unlisted_markers_and_unmapped_email() -> None:
    config = CustomerInput(
        delimiter=",",
        extra_columns="reject",
        columns=CustomerColumns(customer_id="id", name="nome"),
        null_markers=("NULL",),
    )

    result = normalize_customer(
        {"customer_id": " NULL ", "name": "", "email": None}, config
    )

    assert result.values == CustomerValues(" NULL ", "", None)
    assert result.transformations == ()
    assert result.issues == ()


@pytest.mark.parametrize(
    ("date_format", "expected"),
    [("%d/%m/%Y", date(2024, 4, 3)), ("%m/%d/%Y", date(2024, 3, 4))],
)
def test_ambiguous_date_follows_configured_order(
    date_format: Literal["%d/%m/%Y", "%m/%d/%Y"], expected: date
) -> None:
    result = normalize_order(
        _order_fields(ordered_at="03/04/2024"), _order_input(date_format=date_format)
    )

    assert result.values == OrderValues("0001", "0074", expected, Decimal("123.45"))
    assert result.transformations == (
        Transformation(
            "normalize_date", "ordered_at", "03/04/2024", expected.isoformat()
        ),
    )
    assert result.issues == ()


@pytest.mark.parametrize(
    "invalid", ["2023-02-29", "2024-2-29", "29/02/2024", "２０２４-02-29", ""]
)
def test_date_requires_a_real_calendar_date_in_the_exact_configured_format(
    invalid: str,
) -> None:
    result = normalize_order(_order_fields(ordered_at=invalid), _order_input())

    assert result.values == OrderValues("0001", "0074", None, Decimal("123.45"))
    assert [(issue.code, issue.field) for issue in result.issues] == [
        ("invalid_date", "ordered_at")
    ]
    assert result.transformations == ()


def test_decimal_conversion_is_exact_and_traces_whitespace_before_locale_conversion() -> (
    None
):
    raw = " 0123456789012345678901234,5 "
    canonical = "123456789012345678901234.50"
    config = _order_input(decimal_separator=",", trim_whitespace=True)

    with localcontext() as context:
        context.prec = 5
        result = normalize_order(_order_fields(amount=raw), config)

    assert result.values.ordered_at == date(2024, 2, 29)
    assert result.values.amount is not None
    assert result.values.amount.as_tuple() == Decimal(canonical).as_tuple()
    assert result.transformations == (
        Transformation("trim_whitespace", "amount", raw, raw.strip()),
        Transformation("normalize_decimal", "amount", raw.strip(), canonical),
    )
    assert result.issues == ()


@pytest.mark.parametrize(
    "invalid", ["1.00", "1,000", "1.000,00", "1e3", ",10", "1,", "--1", "NaN"]
)
def test_decimal_requires_configured_syntax_and_scale(invalid: str) -> None:
    result = normalize_order(
        _order_fields(amount=invalid), _order_input(decimal_separator=",")
    )

    assert result.values.amount is None
    assert [(issue.code, issue.field) for issue in result.issues] == [
        ("invalid_decimal", "amount")
    ]
    assert result.transformations == ()


def test_decimal_preserves_negative_values_for_later_business_validation() -> None:
    fields = _order_fields(amount="-001")

    result = normalize_order(fields, _order_input(decimal_places=0))

    assert result.values.amount == Decimal("-1")
    assert result.transformations == (
        Transformation("normalize_decimal", "amount", "-001", "-1"),
    )
    assert result.issues == ()


def test_explicit_null_markers_skip_typed_parsing() -> None:
    config = _order_input(null_markers=("", "N/A"))

    result = normalize_order(_order_fields(ordered_at="", amount="N/A"), config)

    assert result.values == OrderValues("0001", "0074", None, None)
    assert result.transformations == (
        Transformation("null_marker", "ordered_at", "", None),
        Transformation("null_marker", "amount", "N/A", None),
    )
    assert result.issues == ()
