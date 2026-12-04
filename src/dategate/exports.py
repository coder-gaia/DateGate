"""Exportação de relatórios em conjuntos de arquivos para inspeção local."""

import csv
import errno
import os
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from dategate.report import (
    DatasetKind,
    Issue,
    Report,
    ReportFile,
    canonical_json,
    report_json,
)

_NORMALIZED_COLUMNS: dict[DatasetKind, tuple[str, ...]] = {
    "customers": ("customer_id", "name", "email"),
    "orders": ("order_id", "customer_id", "ordered_at", "amount"),
}
_SOURCE_COLUMNS = ("record_index", "line_start", "line_end")
_ISSUE_COLUMNS = (
    "dataset",
    *_SOURCE_COLUMNS,
    "field",
    "source_column",
    "code",
    "severity",
    "message",
    "original_value",
    "related",
)
_FORMULA_STARTS = ("=", "+", "-", "@", "＝", "＋", "－", "＠")
_COMPARE_CHUNK_SIZE = 64 * 1024

type _Cell = str | int | None


@dataclass(frozen=True, slots=True)
class ExecutionMetadata:
    started_at: str
    validation_duration_ms: int


def export_report(
    report: Report, target: Path, *, execution: ExecutionMetadata | None = None
) -> None:
    """Publica todos os arquivos de uma vez e permite repetir uma exportação idêntica."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".dategate-export-") as temporary:
        stage = Path(temporary)
        (stage / "report.json").write_bytes(report_json(report))
        for source in report.files:
            _write_records(stage, source)
        _write_csv(stage / "issues.csv", _ISSUE_COLUMNS, map(_issue_row, report.issues))
        if execution is not None:
            (stage / "execution.json").write_bytes(canonical_json(asdict(execution)))

        if not os.path.lexists(target):
            try:
                stage.rename(target)
            except OSError:
                if not os.path.lexists(target):
                    raise
            else:
                return

        if not _same_exports(stage, target):
            raise FileExistsError(
                errno.EEXIST, "O destino já contém dados diferentes.", target
            )


def _write_records(directory: Path, source: ReportFile) -> None:
    fields = _NORMALIZED_COLUMNS[source.dataset]
    accepted_headers = fields + tuple(
        f"extra:{header}" for header in source.extra_headers
    )
    accepted_rows = (
        tuple(row.normalized[field] for field in fields)
        + tuple(row.original[header] for header in source.extra_headers)
        for row in source.records
        if row.status == "accepted"
    )
    _write_csv(
        directory / f"{source.dataset}.accepted.csv", accepted_headers, accepted_rows
    )

    rejected_headers = _SOURCE_COLUMNS + tuple(
        f"original:{header}" for header in source.headers
    )
    rejected_rows = (
        (row.index, row.line_start, row.line_end)
        + tuple(row.original[header] for header in source.headers)
        for row in source.records
        if row.status == "rejected"
    )
    _write_csv(
        directory / f"{source.dataset}.rejected.csv", rejected_headers, rejected_rows
    )


def _issue_row(issue: Issue) -> tuple[_Cell, ...]:
    location = issue.location
    return (
        location.dataset,
        location.record_index,
        location.line_start,
        location.line_end,
        issue.field,
        issue.source_column,
        issue.code,
        issue.severity,
        issue.message,
        issue.original_value,
        canonical_json(
            [related.model_dump(mode="json") for related in issue.related]
        ).decode("utf-8"),
    )


def _write_csv(
    path: Path, headers: Sequence[str], rows: Iterable[Sequence[_Cell]]
) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, quoting=csv.QUOTE_ALL)
        writer.writerow(_spreadsheet_cell(header) for header in headers)
        writer.writerows((_spreadsheet_cell(value) for value in row) for row in rows)


def _spreadsheet_cell(value: _Cell) -> _Cell:
    if not isinstance(value, str):
        return value
    content = value.lstrip()
    leading_whitespace = value[: len(value) - len(content)]
    dangerous_start = content.startswith(_FORMULA_STARTS) or any(
        char in leading_whitespace for char in "\t\r\n"
    )
    if dangerous_start or "\0" in value:
        return "'" + value
    return value


def _same_exports(stage: Path, target: Path) -> bool:
    if target.is_symlink() or target.is_junction() or not target.is_dir():
        return False
    expected_files = {file.name: file for file in stage.iterdir()}
    if {file.name for file in target.iterdir()} != expected_files.keys():
        return False
    return all(
        _same_file(expected, target / name) for name, expected in expected_files.items()
    )


def _same_file(expected: Path, existing: Path) -> bool:
    if existing.is_symlink() or not existing.is_file():
        return False
    with expected.open("rb") as source, existing.open("rb") as destination:
        while block := source.read(_COMPARE_CHUNK_SIZE):
            if destination.read(_COMPARE_CHUNK_SIZE) != block:
                return False
        return destination.read(1) == b""
