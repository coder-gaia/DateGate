"""Gera os relatórios públicos dos exemplos sintéticos do repositório."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal

from pydantic import ValidationError

from dategate.config import load_config
from dategate.exports import export_report
from dategate.report import DatasetKind, FileSummary, Report, canonical_json
from dategate.validation import validate_batch

type _IssueKey = tuple[DatasetKind, Literal["error", "warning"], str]

_DOWNLOAD_FILES = {
    "customers_accepted": "customers.accepted.csv",
    "orders_accepted": "orders.accepted.csv",
    "customers_rejected": "customers.rejected.csv",
    "orders_rejected": "orders.rejected.csv",
    "issues": "issues.csv",
}


class DemoExpectationError(RuntimeError):
    """A configuração ou os resultados da demonstração estão fora do esperado."""


@dataclass(frozen=True, slots=True)
class _DemoBatch:
    id: str
    title: str
    summaries: dict[DatasetKind, FileSummary]
    issues: dict[_IssueKey, int]


_DEMO_BATCHES = (
    _DemoBatch(
        id="valid",
        title="Lote válido",
        summaries={
            "customers": FileSummary(total=2, accepted=2, rejected=0, warnings=1),
            "orders": FileSummary(total=2, accepted=2, rejected=0, warnings=0),
        },
        issues={("customers", "warning", "identifier_whitespace_normalized"): 1},
    ),
    _DemoBatch(
        id="inconsistent",
        title="Lote com inconsistências",
        summaries={
            "customers": FileSummary(total=6, accepted=2, rejected=4, warnings=1),
            "orders": FileSummary(total=9, accepted=2, rejected=7, warnings=0),
        },
        issues={
            ("customers", "error", "duplicate_customer_id"): 2,
            ("customers", "error", "invalid_email"): 1,
            ("customers", "error", "required_field"): 2,
            ("customers", "warning", "identifier_whitespace_normalized"): 1,
            ("orders", "error", "customer_duplicated"): 1,
            ("orders", "error", "customer_invalid"): 1,
            ("orders", "error", "customer_not_found"): 1,
            ("orders", "error", "duplicate_order_id"): 2,
            ("orders", "error", "invalid_date"): 1,
            ("orders", "error", "invalid_decimal"): 1,
            ("orders", "error", "negative_amount"): 1,
            ("orders", "error", "required_field"): 1,
        },
    ),
)


def generate_demo(root: Path, output: Path) -> Path:
    """Valida os lotes sintéticos, exporta seus arquivos e publica o manifesto."""
    rules = root / "rules" / "customers-orders.v1.json"
    try:
        config = load_config(rules)
    except OSError as error:
        raise DemoExpectationError(
            "Abra a raiz do DateGate, onde fica rules/customers-orders.v1.json."
        ) from error
    except ValidationError as error:
        raise DemoExpectationError(
            "A configuração da demonstração é inválida."
        ) from error
    reports: list[tuple[_DemoBatch, Report]] = []
    for batch in _DEMO_BATCHES:
        inputs = root / "examples" / batch.id
        report = validate_batch(inputs / "customers.csv", inputs / "orders.csv", config)
        _check_expected_results(batch, report)
        reports.append((batch, report))

    batches = []
    for batch, report in reports:
        export_report(report, output / "batches" / report.report_id, execution=None)
        relative = f"batches/{report.report_id}"
        batches.append(
            {
                "id": batch.id,
                "title": batch.title,
                "report_id": report.report_id,
                "report": f"{relative}/report.json",
                "downloads": {
                    key: f"{relative}/{name}" for key, name in _DOWNLOAD_FILES.items()
                },
            }
        )

    manifest = output / "manifest.json"
    _write_manifest(
        manifest, canonical_json({"schema_version": "1.0.0", "batches": batches})
    )
    return manifest


def _check_expected_results(batch: _DemoBatch, report: Report) -> None:
    summaries = {file.dataset: file.summary for file in report.files}
    if summaries != batch.summaries:
        raise DemoExpectationError(
            f"O lote {batch.id!r} apresentou contagens diferentes das esperadas. "
            f"Esperado {batch.summaries}. Recebido {summaries}."
        )

    issues = Counter(
        (issue.location.dataset, issue.severity, issue.code) for issue in report.issues
    )
    if issues != batch.issues:
        raise DemoExpectationError(
            f"O lote {batch.id!r} apresentou problemas diferentes dos esperados. "
            f"Esperado {batch.issues}. Recebido {dict(sorted(issues.items()))}."
        )


def _write_manifest(path: Path, data: bytes) -> None:
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=".manifest-", suffix=".tmp", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(data)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
