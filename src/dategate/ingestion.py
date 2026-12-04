"""Leitura e normalização de um par de CSVs locais."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from dategate.config import BatchConfig, CsvInput, Limits
from dategate.csv_reader import CsvInputError, read_csv
from dategate.normalization import (
    CustomerValues,
    NormalizationIssue,
    NormalizedRecord,
    OrderValues,
    Transformation,
    normalize_customer,
    normalize_order,
)


@dataclass(frozen=True, slots=True)
class IngestedRecord[T]:
    index: int
    line_start: int
    line_end: int
    original: Mapping[str, str]
    values: T
    transformations: tuple[Transformation, ...]
    issues: tuple[NormalizationIssue, ...]


@dataclass(frozen=True, slots=True)
class IngestedFile[T]:
    filename: str
    sha256: str
    headers: tuple[str, ...]
    extra_headers: tuple[str, ...]
    records: tuple[IngestedRecord[T], ...]


@dataclass(frozen=True, slots=True)
class IngestedBatch:
    rules_version: str
    currency: str
    customers: IngestedFile[CustomerValues]
    orders: IngestedFile[OrderValues]


def ingest_batch(
    customers_path: Path, orders_path: Path, config: BatchConfig
) -> IngestedBatch:
    """Lê os dois arquivos e preserva a origem dos valores e das conversões."""
    customers = config.customers.columns
    orders = config.orders.columns
    return IngestedBatch(
        rules_version=config.rules_version,
        currency=config.orders.currency,
        customers=_ingest_file(
            customers_path,
            config.customers,
            config.limits,
            {
                "customer_id": customers.customer_id,
                "name": customers.name,
                "email": customers.email,
            },
            lambda fields: normalize_customer(fields, config.customers),
        ),
        orders=_ingest_file(
            orders_path,
            config.orders,
            config.limits,
            {
                "order_id": orders.order_id,
                "customer_id": orders.customer_id,
                "ordered_at": orders.ordered_at,
                "amount": orders.amount,
            },
            lambda fields: normalize_order(fields, config.orders),
        ),
    )


def _ingest_file[T](
    path: Path,
    config: CsvInput,
    limits: Limits,
    columns: Mapping[str, str | None],
    normalize: Callable[[Mapping[str, str | None]], NormalizedRecord[T]],
) -> IngestedFile[T]:
    filename = path.name
    try:
        with path.open("rb") as source:
            raw = read_csv(
                source,
                filename=filename,
                delimiter=config.delimiter,
                max_bytes=limits.max_bytes,
                max_records=limits.max_records,
                max_columns=limits.max_columns,
            )
    except OSError as error:
        raise CsvInputError(
            filename, "unreadable_file", "Não foi possível ler o arquivo."
        ) from error

    mapped = {header for header in columns.values() if header is not None}
    missing = sorted(mapped.difference(raw.headers))
    if missing:
        raise CsvInputError(
            filename, "missing_columns", f"Colunas ausentes: {', '.join(missing)}."
        )

    extra = tuple(header for header in raw.headers if header not in mapped)
    if extra and config.extra_columns == "reject":
        raise CsvInputError(
            filename, "extra_columns", f"Colunas extras: {', '.join(extra)}."
        )

    records = []
    for row in raw.records:
        original = dict(zip(raw.headers, row.values, strict=True))
        fields = {
            key: original[header] if header is not None else None
            for key, header in columns.items()
        }
        normalized = normalize(fields)
        records.append(
            IngestedRecord(
                index=row.index,
                line_start=row.line_start,
                line_end=row.line_end,
                original=MappingProxyType(original),
                values=normalized.values,
                transformations=normalized.transformations,
                issues=normalized.issues,
            )
        )
    return IngestedFile(filename, raw.sha256, raw.headers, extra, tuple(records))
