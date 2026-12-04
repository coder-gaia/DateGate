"""Validação de lotes e construção do relatório determinístico."""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from typing import Literal

from dategate.config import BatchConfig
from dategate.ingestion import CsvSource, IngestedFile, IngestedRecord, ingest_batch
from dategate.key_checks import CustomerKey, OrderKey, find_key_issues
from dategate.normalization import CustomerValues, OrderValues
from dategate.report import (
    SCHEMA_VERSION,
    DatasetKind,
    FileSummary,
    Issue,
    Report,
    ReportFile,
    ReportRecord,
    ReportTransformation,
    SourceLocation,
    canonical_json,
)

_LOCAL_ATOM = r"[a-zA-Z0-9!#$%&'*+/=?^_`{|}~-]+"
_HOST_LABEL = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
_EMAIL = re.compile(
    rf"{_LOCAL_ATOM}(?:\.{_LOCAL_ATOM})*@(?:{_HOST_LABEL}\.)+{_HOST_LABEL}"
)
_IDENTIFIER_FIELDS = {"customer_id", "order_id"}
_KEY_MESSAGES = {
    "duplicate_customer_id": "O identificador aparece em mais de um registro de clientes.",
    "duplicate_order_id": "O identificador aparece em mais de um registro de pedidos.",
    "customer_not_found": "O identificador não aparece no arquivo de clientes.",
    "customer_duplicated": "O identificador aparece em mais de um registro de clientes.",
    "customer_invalid": "O registro referenciado no arquivo de clientes tem erros.",
}


@dataclass(frozen=True, slots=True)
class _Origin:
    location: SourceLocation
    original: Mapping[str, str]
    columns: Mapping[str, str | None]

    def issue(
        self,
        field: str,
        code: str,
        message: str,
        *,
        severity: Literal["error", "warning"] = "error",
        related: tuple[SourceLocation, ...] = (),
    ) -> Issue:
        source_column = self.columns[field]
        return Issue(
            code=code,
            severity=severity,
            location=self.location,
            field=field,
            source_column=source_column,
            original_value=self.original[source_column]
            if source_column is not None
            else None,
            message=message,
            related=related,
        )


def validate_batch(
    customers_path: Path | CsvSource, orders_path: Path | CsvSource, config: BatchConfig
) -> Report:
    """Valida os arquivos com a configuração fornecida e mantém os dados de origem."""
    batch = ingest_batch(customers_path, orders_path, config)
    customer_origins = _origins(
        "customers", batch.customers, config.customers.columns.model_dump()
    )
    order_origins = _origins("orders", batch.orders, config.orders.columns.model_dump())
    issues: list[Issue] = []
    customer_keys: list[CustomerKey] = []
    for customer in batch.customers.records:
        origin = customer_origins[customer.index]
        customer_values = customer.values
        local_issues = _field_issues(
            origin,
            customer,
            {"customer_id": customer_values.customer_id, "name": customer_values.name},
        )
        email = customer_values.email
        if email and not _valid_email(email):
            local_issues.append(
                origin.issue(
                    "email",
                    "invalid_email",
                    "Informe um email válido com domínio completo.",
                )
            )
        issues.extend(local_issues)
        customer_keys.append(
            CustomerKey(
                customer.index,
                customer_values.customer_id,
                all(i.severity != "error" for i in local_issues),
            )
        )

    order_keys: list[OrderKey] = []
    for order in batch.orders.records:
        origin = order_origins[order.index]
        values = order.values
        issues.extend(
            _field_issues(
                origin,
                order,
                {
                    "order_id": values.order_id,
                    "customer_id": values.customer_id,
                    "ordered_at": values.ordered_at,
                    "amount": values.amount,
                },
            )
        )
        if values.amount is not None and values.amount < 0:
            issues.append(
                origin.issue(
                    "amount",
                    "negative_amount",
                    "O valor do pedido deve ser maior ou igual a zero.",
                )
            )
        order_keys.append(OrderKey(order.index, values.order_id, values.customer_id))

    origins = {"customers": customer_origins, "orders": order_origins}
    for key_issue in find_key_issues(customer_keys, order_keys):
        origin = origins[key_issue.dataset][key_issue.index]
        related_index = key_issue.related_customer_index
        related = (
            (customer_origins[related_index].location,)
            if related_index is not None
            else ()
        )
        issues.append(
            origin.issue(
                key_issue.field,
                key_issue.code,
                _KEY_MESSAGES[key_issue.code],
                related=related,
            )
        )

    issues.sort(
        key=lambda issue: (
            issue.location.dataset,
            issue.location.record_index,
            issue.field,
            issue.code,
        )
    )
    files = (
        _report_file("customers", batch.customers, issues, _customer_values),
        _report_file("orders", batch.orders, issues, _order_values),
    )
    return _report(config, files, tuple(issues))


def _origins[T](
    dataset: DatasetKind, file: IngestedFile[T], columns: Mapping[str, str | None]
) -> dict[int, _Origin]:
    return {
        row.index: _Origin(
            SourceLocation(
                dataset=dataset,
                record_index=row.index,
                line_start=row.line_start,
                line_end=row.line_end,
            ),
            row.original,
            columns,
        )
        for row in file.records
    }


def _field_issues[T](
    origin: _Origin,
    row: IngestedRecord[T],
    required: Mapping[str, str | date | Decimal | None],
) -> list[Issue]:
    issues = [
        origin.issue(issue.field, issue.code, issue.message) for issue in row.issues
    ]
    invalid_fields = {issue.field for issue in row.issues}
    for field, value in required.items():
        if field not in invalid_fields and (
            value is None or isinstance(value, str) and not value.strip()
        ):
            issues.append(
                origin.issue(field, "required_field", "Preencha o campo obrigatório.")
            )

    for step in row.transformations:
        if step.rule == "trim_whitespace" and step.field in _IDENTIFIER_FIELDS:
            issues.append(
                origin.issue(
                    step.field,
                    "identifier_whitespace_normalized",
                    "Espaços externos foram removidos do identificador.",
                    severity="warning",
                )
            )
    return issues


def _valid_email(value: str) -> bool:
    local, _, _ = value.partition("@")
    return (
        len(value) <= 254 and len(local) <= 64 and _EMAIL.fullmatch(value) is not None
    )


def _customer_values(values: CustomerValues) -> dict[str, str | None]:
    return {
        "customer_id": values.customer_id,
        "name": values.name,
        "email": values.email,
    }


def _order_values(values: OrderValues) -> dict[str, str | None]:
    return {
        "order_id": values.order_id,
        "customer_id": values.customer_id,
        "ordered_at": values.ordered_at.isoformat()
        if values.ordered_at is not None
        else None,
        "amount": format(values.amount, "f") if values.amount is not None else None,
    }


def _report_file[T](
    dataset: DatasetKind,
    file: IngestedFile[T],
    issues: list[Issue],
    normalized_values: Callable[[T], dict[str, str | None]],
) -> ReportFile:
    local_issues = [issue for issue in issues if issue.location.dataset == dataset]
    rejected = {
        issue.location.record_index
        for issue in local_issues
        if issue.severity == "error"
    }
    total = len(file.records)
    records = tuple(
        ReportRecord(
            index=row.index,
            line_start=row.line_start,
            line_end=row.line_end,
            status="rejected" if row.index in rejected else "accepted",
            original=dict(row.original),
            normalized=normalized_values(row.values),
            transformations=tuple(
                ReportTransformation(
                    rule=step.rule,
                    field=step.field,
                    before=step.before,
                    after=step.after,
                )
                for step in row.transformations
            ),
        )
        for row in file.records
    )
    return ReportFile(
        dataset=dataset,
        filename=file.filename,
        sha256=file.sha256,
        headers=file.headers,
        extra_headers=file.extra_headers,
        summary=FileSummary(
            total=total,
            accepted=total - len(rejected),
            rejected=len(rejected),
            warnings=sum(issue.severity == "warning" for issue in local_issues),
        ),
        records=records,
    )


def _report(
    config: BatchConfig, files: tuple[ReportFile, ReportFile], issues: tuple[Issue, ...]
) -> Report:
    configuration_sha256 = sha256(
        canonical_json(config.model_dump(mode="json"))
    ).hexdigest()
    engine_version = version("dategate")
    identity = {
        "schema_version": SCHEMA_VERSION,
        "engine_version": engine_version,
        "configuration_sha256": configuration_sha256,
        "files": [
            {"dataset": file.dataset, "filename": file.filename, "sha256": file.sha256}
            for file in files
        ],
    }
    return Report(
        schema_version=SCHEMA_VERSION,
        engine_version=engine_version,
        rules_version=config.rules_version,
        configuration_sha256=configuration_sha256,
        report_id=sha256(canonical_json(identity)).hexdigest(),
        currency=config.orders.currency,
        files=files,
        issues=issues,
    )
