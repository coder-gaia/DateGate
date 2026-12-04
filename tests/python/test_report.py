import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from dategate.report import (
    REPORT_SCHEMA_PATH,
    SCHEMA_VERSION,
    FileSummary,
    Issue,
    Report,
    ReportFile,
    ReportRecord,
    ReportTransformation,
    SourceLocation,
    canonical_json,
    report_json,
    report_schema_json,
)


def test_canonical_json_sorts_keys_and_keeps_utf8_text() -> None:
    first = {"z": [2, 1], "a": {"valor": None, "ação": "á"}}
    second = {"a": {"ação": "á", "valor": None}, "z": [2, 1]}

    assert canonical_json(first) == canonical_json(second)
    assert canonical_json(first) == '{"a":{"ação":"á","valor":null},"z":[2,1]}'.encode()


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_canonical_json_rejects_non_finite_numbers(value: float) -> None:
    with pytest.raises(ValueError):
        canonical_json({"value": value})


def test_report_serializes_defaults_and_round_trips_strictly() -> None:
    report = Report(
        engine_version="0.1.0",
        rules_version="test.1",
        configuration_sha256="a" * 64,
        report_id="b" * 64,
        currency="BRL",
        files=(
            ReportFile(
                dataset="customers",
                filename="clientes.csv",
                sha256="c" * 64,
                headers=("id", "nome", "notas"),
                extra_headers=("notas",),
                summary=FileSummary(total=1, accepted=1, rejected=0, warnings=1),
                records=(
                    ReportRecord(
                        index=1,
                        line_start=2,
                        line_end=3,
                        status="accepted",
                        original={"id": "0001", "nome": " Alê ", "notas": "a\r\nb"},
                        normalized={
                            "customer_id": "0001",
                            "name": "Alê",
                            "email": None,
                        },
                        transformations=(
                            ReportTransformation(
                                rule="trim_whitespace",
                                field="name",
                                before=" Alê ",
                                after="Alê",
                            ),
                        ),
                    ),
                ),
            ),
            ReportFile(
                dataset="orders",
                filename="pedidos.csv",
                sha256="d" * 64,
                headers=("id",),
                extra_headers=(),
                summary=FileSummary(total=0, accepted=0, rejected=0, warnings=0),
                records=(),
            ),
        ),
        issues=(
            Issue(
                code="notice",
                severity="warning",
                location=SourceLocation(
                    dataset="customers", record_index=1, line_start=2, line_end=3
                ),
                field="name",
                source_column="nome",
                original_value=" Alê ",
                message="Conferir origem.",
            ),
        ),
    )

    payload = report_json(report)
    decoded = json.loads(payload)

    assert decoded["schema_version"] == SCHEMA_VERSION
    assert decoded["issues"][0]["related"] == []
    assert decoded["files"][0]["records"][0]["original"]["notas"] == "a\r\nb"
    assert Report.model_validate_json(payload) == report
    assert report_json(Report.model_validate_json(payload)) == payload

    decoded["schema_version"] = "2.0.0"
    with pytest.raises(ValidationError, match="schema_version"):
        Report.model_validate_json(canonical_json(decoded))


def test_report_models_reject_coercion_extra_fields_and_reassignment() -> None:
    source = SourceLocation(
        dataset="customers", record_index=1, line_start=2, line_end=3
    )

    with pytest.raises(ValidationError, match="int_type"):
        SourceLocation.model_validate(source.model_dump() | {"record_index": "1"})
    with pytest.raises(ValidationError, match="extra_forbidden"):
        SourceLocation.model_validate(
            source.model_dump() | {"filename": "clientes.csv"}
        )
    with pytest.raises(ValidationError, match="frozen_instance"):
        source.line_end = 4


def test_checked_in_schema_matches_versioned_serialization_contract() -> None:
    schema_path = Path(__file__).resolve().parents[2] / REPORT_SCHEMA_PATH
    schema = report_schema_json()

    assert schema_path.read_bytes() == schema
    decoded = json.loads(schema)
    assert decoded["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert decoded["properties"]["schema_version"]["const"] == SCHEMA_VERSION
    assert "schema_version" in decoded["required"]
    assert "related" in decoded["$defs"]["Issue"]["required"]
