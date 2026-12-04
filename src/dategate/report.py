"""Contrato versionado e serialização dos relatórios do DateGate."""

import json
from argparse import ArgumentParser
from pathlib import Path
from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt

SCHEMA_VERSION: Final = "1.0.0"
REPORT_SCHEMA_PATH = Path("shared/schemas/report.v1.schema.json")
DatasetKind = Literal["customers", "orders"]

type Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class _ReportModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        json_schema_serialization_defaults_required=True,
    )


class SourceLocation(_ReportModel):
    dataset: DatasetKind
    record_index: PositiveInt
    line_start: PositiveInt
    line_end: PositiveInt


class Issue(_ReportModel):
    code: str
    severity: Literal["error", "warning"]
    location: SourceLocation
    field: str
    source_column: str | None
    original_value: str | None
    message: str
    related: tuple[SourceLocation, ...] = ()


class ReportTransformation(_ReportModel):
    rule: str
    field: str
    before: str | None
    after: str | None


class ReportRecord(_ReportModel):
    index: PositiveInt
    line_start: PositiveInt
    line_end: PositiveInt
    status: Literal["accepted", "rejected"]
    original: dict[str, str]
    normalized: dict[str, str | None]
    transformations: tuple[ReportTransformation, ...]


class FileSummary(_ReportModel):
    total: NonNegativeInt
    accepted: NonNegativeInt
    rejected: NonNegativeInt
    warnings: NonNegativeInt


class ReportFile(_ReportModel):
    dataset: DatasetKind
    filename: str
    sha256: Sha256
    headers: tuple[str, ...]
    extra_headers: tuple[str, ...]
    summary: FileSummary
    records: tuple[ReportRecord, ...]


class Report(_ReportModel):
    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    engine_version: str
    rules_version: str
    configuration_sha256: Sha256
    report_id: Sha256
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    files: tuple[ReportFile, ReportFile]
    issues: tuple[Issue, ...]


def canonical_json(value: object) -> bytes:
    """Serializa um valor JSON em UTF-8 para armazenamento e cálculo de hashes."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def report_json(report: Report) -> bytes:
    return canonical_json(report.model_dump(mode="json"))


def report_schema_json() -> bytes:
    """Gera o esquema da representação serializada consumida pela interface."""
    schema = Report.model_json_schema(mode="serialization")
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    return (
        json.dumps(schema, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode("utf-8")


def _main() -> None:
    parser = ArgumentParser(description="Exporta o JSON Schema do relatório DateGate.")
    parser.add_argument("output", type=Path, nargs="?", default=REPORT_SCHEMA_PATH)
    output: Path = parser.parse_args().output
    output.write_bytes(report_schema_json())


if __name__ == "__main__":
    _main()
