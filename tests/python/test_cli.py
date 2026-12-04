import json
from pathlib import Path
from typing import Never

import pytest

from dategate.cli import main
from dategate.report import Report

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "rules" / "customers-orders.v1.json"


def validate_args(
    customers: Path, orders: Path, rules: Path, output: Path
) -> list[str]:
    return [
        "validate",
        "--customers",
        str(customers),
        "--orders",
        str(orders),
        "--rules",
        str(rules),
        "--output",
        str(output),
    ]


def test_help_lists_the_cli_name(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])

    assert exc_info.value.code == 0
    help_text = capsys.readouterr().out
    assert "usage: dategate" in help_text
    assert "validate" in help_text
    assert "demo" in help_text


@pytest.mark.parametrize(
    ("case", "code", "rejected"), [("valid", 0, 0), ("inconsistent", 1, 11)]
)
def test_validates_and_exports_when_paths_have_spaces(
    tmp_path: Path,
    case: str,
    code: int,
    rejected: int,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixtures = ROOT / "examples" / case
    customers = tmp_path / "input customers.csv"
    orders = tmp_path / "input orders.csv"
    customers.write_bytes((fixtures / "customers.csv").read_bytes())
    orders.write_bytes((fixtures / "orders.csv").read_bytes())
    output = tmp_path / "output files"

    assert main(validate_args(customers, orders, RULES, output)) == code

    (report_path,) = output.glob("run-*/report.json")
    report = Report.model_validate_json(report_path.read_bytes())
    metadata = json.loads(report_path.with_name("execution.json").read_bytes())
    assert sum(source.summary.rejected for source in report.files) == rejected
    assert metadata["started_at"].endswith("+00:00")
    assert metadata["validation_duration_ms"] >= 0
    assert str(report_path) in capsys.readouterr().out
    assert customers.read_bytes() == (fixtures / "customers.csv").read_bytes()
    assert orders.read_bytes() == (fixtures / "orders.csv").read_bytes()


def test_rejects_invalid_input_without_publishing_outputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    customers = ROOT / "examples" / "invalid-header" / "customers.csv"
    orders = ROOT / "examples" / "valid" / "orders.csv"
    output = tmp_path / "results"

    assert main(validate_args(customers, orders, RULES, output)) == 2
    assert "nome" in capsys.readouterr().err
    assert not output.exists()


def test_rejects_invalid_configuration_before_reading_the_csvs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rules = tmp_path / "rules.json"
    rules.write_text("{}", encoding="utf-8")
    missing = tmp_path / "not-read.csv"
    output = tmp_path / "results"

    assert main(validate_args(missing, missing, rules, output)) == 2
    assert "Configuração inválida" in capsys.readouterr().err
    assert not output.exists()


def test_reports_internal_failures_without_exposing_details(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(*args: object) -> Never:
        raise RuntimeError("detalhe interno do erro")

    monkeypatch.setattr("dategate.cli.validate_batch", fail)
    output = tmp_path / "results"
    missing = tmp_path / "not-read.csv"

    assert main(validate_args(missing, missing, RULES, output)) == 3
    assert capsys.readouterr().err.strip() == "Falha interna ao executar o DateGate."
    assert not output.exists()


def test_demo_is_available_from_the_repository_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(ROOT)
    output = tmp_path / "demo"

    assert main(["demo", "--output", str(output)]) == 0

    assert (output / "manifest.json").is_file()


def test_demo_explains_which_folder_to_use(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "demo"

    assert main(["demo", "--output", str(output)]) == 2
    assert "raiz do DateGate" in capsys.readouterr().err
    assert not output.exists()
