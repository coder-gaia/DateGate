"""Conversões de campos CSV com registro de cada alteração textual."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from dategate.config import CsvInput, CustomerInput, OrderInput

_DATE_PATTERNS = {
    "%Y-%m-%d": re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}"),
    "%d/%m/%Y": re.compile(r"[0-9]{2}/[0-9]{2}/[0-9]{4}"),
    "%m/%d/%Y": re.compile(r"[0-9]{2}/[0-9]{2}/[0-9]{4}"),
}
_SIGNED_INTEGER = re.compile(r"[+-]?[0-9]+")
_DIGITS = re.compile(r"[0-9]+")


@dataclass(frozen=True, slots=True)
class Transformation:
    rule: str
    field: str
    before: str | None
    after: str | None


@dataclass(frozen=True, slots=True)
class NormalizationIssue:
    code: str
    field: str
    message: str


@dataclass(frozen=True, slots=True)
class CustomerValues:
    customer_id: str | None
    name: str | None
    email: str | None


@dataclass(frozen=True, slots=True)
class OrderValues:
    order_id: str | None
    customer_id: str | None
    ordered_at: date | None
    amount: Decimal | None


@dataclass(frozen=True, slots=True)
class NormalizedRecord[T]:
    values: T
    transformations: tuple[Transformation, ...]
    issues: tuple[NormalizationIssue, ...]


type NormalizedCustomer = NormalizedRecord[CustomerValues]
type NormalizedOrder = NormalizedRecord[OrderValues]


def normalize_customer(
    fields: Mapping[str, str | None], config: CustomerInput
) -> NormalizedCustomer:
    transformations: list[Transformation] = []
    values = CustomerValues(
        customer_id=_normalize_text(
            "customer_id", fields["customer_id"], config, transformations
        ),
        name=_normalize_text("name", fields["name"], config, transformations),
        email=_normalize_text("email", fields.get("email"), config, transformations),
    )
    return NormalizedRecord(values, tuple(transformations), ())


def normalize_order(
    fields: Mapping[str, str | None], config: OrderInput
) -> NormalizedOrder:
    transformations: list[Transformation] = []
    issues: list[NormalizationIssue] = []
    order_id = _normalize_text("order_id", fields["order_id"], config, transformations)
    customer_id = _normalize_text(
        "customer_id", fields["customer_id"], config, transformations
    )
    ordered_at_text = _normalize_text(
        "ordered_at", fields["ordered_at"], config, transformations
    )
    ordered_at = _normalize_date(ordered_at_text, config, transformations, issues)
    amount_text = _normalize_text("amount", fields["amount"], config, transformations)
    amount = _normalize_decimal(amount_text, config, transformations, issues)
    return NormalizedRecord(
        OrderValues(order_id, customer_id, ordered_at, amount),
        tuple(transformations),
        tuple(issues),
    )


def _normalize_text(
    field: str,
    value: str | None,
    config: CsvInput,
    transformations: list[Transformation],
) -> str | None:
    if value is None:
        return None
    if config.trim_whitespace:
        trimmed = value.strip()
        if trimmed != value:
            transformations.append(
                Transformation("trim_whitespace", field, value, trimmed)
            )
        value = trimmed
    if value in config.null_markers:
        transformations.append(Transformation("null_marker", field, value, None))
        return None
    return value


def _normalize_date(
    value: str | None,
    config: OrderInput,
    transformations: list[Transformation],
    issues: list[NormalizationIssue],
) -> date | None:
    if value is None:
        return None
    if _DATE_PATTERNS[config.date_format].fullmatch(value):
        try:
            parsed = datetime.strptime(value, config.date_format).date()
        except ValueError:
            pass
        else:
            canonical = parsed.isoformat()
            if value != canonical:
                transformations.append(
                    Transformation("normalize_date", "ordered_at", value, canonical)
                )
            return parsed

    issues.append(
        NormalizationIssue(
            "invalid_date",
            "ordered_at",
            f"Informe uma data válida no formato {config.date_format}.",
        )
    )
    return None


def _normalize_decimal(
    value: str | None,
    config: OrderInput,
    transformations: list[Transformation],
    issues: list[NormalizationIssue],
) -> Decimal | None:
    if value is None:
        return None
    whole, separator, fraction = value.partition(config.decimal_separator)
    places = config.decimal_places
    if not _SIGNED_INTEGER.fullmatch(whole) or (
        separator and (not _DIGITS.fullmatch(fraction) or len(fraction) > places)
    ):
        issues.append(
            NormalizationIssue(
                "invalid_decimal",
                "amount",
                f"Informe um decimal com separador {config.decimal_separator!r} e até {places} casas.",
            )
        )
        return None

    fixed = f"{whole}.{fraction.ljust(places, '0')}" if places else whole
    amount = Decimal(fixed)
    canonical = format(amount, "f")
    if value != canonical:
        transformations.append(
            Transformation("normalize_decimal", "amount", value, canonical)
        )
    return amount
