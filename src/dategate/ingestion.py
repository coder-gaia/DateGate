"""Leitura e normalização de um par de CSVs."""

from collections.abc import Callable, Mapping
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import BinaryIO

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
class CsvSource:
    """Fluxo posicionado no início, com nome lógico e fechamento a cargo do chamador."""

    filename: str
    stream: BinaryIO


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
    customers_path: Path | CsvSource, orders_path: Path | CsvSource, config: BatchConfig
) -> IngestedBatch:
    """Lê os dois arquivos e preserva a origem dos valores e das conversões."""
    return IngestedBatch(
        rules_version=config.rules_version,
        currency=config.orders.currency,
        customers=_ingest_file(
            customers_path,
            config.customers,
            config.limits,
            config.customers.columns.model_dump(),
            lambda fields: normalize_customer(fields, config.customers),
        ),
        orders=_ingest_file(
            orders_path,
            config.orders,
            config.limits,
            config.orders.columns.model_dump(),
            lambda fields: normalize_order(fields, config.orders),
        ),
    )


def _ingest_file[T](
    input_file: Path | CsvSource,
    config: CsvInput,
    limits: Limits,
    columns: Mapping[str, str | None],
    normalize: Callable[[Mapping[str, str | None]], NormalizedRecord[T]],
) -> IngestedFile[T]:
    filename = input_file.name if isinstance(input_file, Path) else input_file.filename
    try:
        opened = (
            input_file.open("rb")
            if isinstance(input_file, Path)
            else nullcontext(input_file.stream)
        )
        with opened as source:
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
