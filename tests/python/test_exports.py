import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from dategate.config import load_config
from dategate.exports import ExecutionMetadata, export_report
from dategate.report import Report, report_json
from dategate.validation import validate_batch

_RULES = Path("rules/customers-orders.v1.json")
_EXECUTION = ExecutionMetadata("2026-12-04T12:00:00Z", 17)


@pytest.fixture
def report(tmp_path: Path) -> Report:
    customers = tmp_path / "clientes.csv"
    customers.write_text(
        "id_cliente;nome;contato;name;record_index\n"
        " 0001 ; Alê ;N/A;origem própria;origem 1\n"
        '0002;"Bruno\nMello";@invalido;origem própria;origem 2\n',
        encoding="utf-8",
        newline="",
    )
    orders = tmp_path / "pedidos.csv"
    orders.write_text(
        "pedido;cliente;data;total\n0100;0001;04/12/2026;12,30\n0101;0002;04/12/2026;10,00\n",
        encoding="utf-8",
    )
    return validate_batch(customers, orders, load_config(_RULES))


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def test_exports_a_partition_and_keeps_execution_metadata_separate(
    tmp_path: Path, report: Report
) -> None:
    target = tmp_path / "out"
    export_report(report, target, execution=_EXECUTION)

    assert (target / "report.json").read_bytes() == report_json(report)
    assert json.loads((target / "execution.json").read_bytes()) == {
        "started_at": "2026-12-04T12:00:00Z",
        "validation_duration_ms": 17,
    }
    assert _read_csv(target / "customers.accepted.csv") == [
        {
            "customer_id": "0001",
            "name": "Alê",
            "email": "",
            "extra:name": "origem própria",
            "extra:record_index": "origem 1",
        }
    ]
    assert _read_csv(target / "customers.rejected.csv") == [
        {
            "record_index": "2",
            "line_start": "3",
            "line_end": "4",
            "original:id_cliente": "0002",
            "original:nome": "Bruno\nMello",
            "original:contato": "'@invalido",
            "original:name": "origem própria",
            "original:record_index": "origem 2",
        }
    ]
    assert _read_csv(target / "orders.accepted.csv") == [
        {
            "order_id": "0100",
            "customer_id": "0001",
            "ordered_at": "2026-12-04",
            "amount": "12.30",
        }
    ]
    assert _read_csv(target / "orders.rejected.csv")[0]["original:pedido"] == "0101"
    issues = _read_csv(target / "issues.csv")
    assert [(row["dataset"], row["code"]) for row in issues] == [
        ("customers", "identifier_whitespace_normalized"),
        ("customers", "invalid_email"),
        ("orders", "customer_invalid"),
    ]
    assert issues[1]["original_value"] == "'@invalido"
    assert json.loads(issues[2]["related"]) == [
        {"dataset": "customers", "record_index": 2, "line_start": 3, "line_end": 4}
    ]


def test_quotes_formula_prefixes_in_csv_and_preserves_originals_in_json(
    tmp_path: Path,
) -> None:
    values = (
        "=1+1",
        "  +1+1",
        "\u00a0-2",
        "@soma",
        " \ttexto",
        "\rtexto",
        "\ntexto",
        "\0texto",
        "＝1+1",
        "＋1+1",
        "－1+1",
        "＠soma",
        'texto "com aspas", vírgula e\nquebra',
    )
    customers = tmp_path / "clientes.csv"
    with customers.open("w", encoding="utf-8", newline="") as source:
        writer = csv.writer(source, delimiter=";")
        writer.writerow(("id_cliente", "nome", "contato", "nota"))
        writer.writerows(
            (f"{index:04}", "=1+1", "N/A", value)
            for index, value in enumerate(values, start=1)
        )
    orders = tmp_path / "pedidos.csv"
    orders.write_text("pedido;cliente;data;total\n", encoding="utf-8")
    report = validate_batch(customers, orders, load_config(_RULES))

    target = tmp_path / "out"
    export_report(report, target)

    rows = _read_csv(target / "customers.accepted.csv")
    assert [row["extra:nota"] for row in rows] == [
        *("'" + value for value in values[:-1]),
        values[-1],
    ]
    assert all(row["name"] == "'=1+1" for row in rows)
    restored = Report.model_validate_json((target / "report.json").read_bytes())
    assert tuple(row.original["nota"] for row in restored.files[0].records) == values
    assert all(row.normalized["name"] == "=1+1" for row in restored.files[0].records)
    assert not (target / "execution.json").exists()


def test_repeats_identical_exports_and_preserves_changed_targets(
    tmp_path: Path, report: Report
) -> None:
    target = tmp_path / "out"
    export_report(report, target)
    expected = {item.name: item.read_bytes() for item in target.iterdir()}
    export_report(report, target)
    assert {item.name: item.read_bytes() for item in target.iterdir()} == expected

    changed = target / "issues.csv"
    changed.write_bytes(b"existing different information")
    with pytest.raises(FileExistsError):
        export_report(report, target)

    assert changed.read_bytes() == b"existing different information"
    assert list(tmp_path.glob(".dategate-export-*")) == []


def test_refuses_to_replace_an_existing_empty_directory(
    tmp_path: Path, report: Report
) -> None:
    target = tmp_path / "out"
    target.mkdir()

    with pytest.raises(FileExistsError):
        export_report(report, target)

    assert list(target.iterdir()) == []


def test_reuses_the_winning_directory_when_two_exports_publish_together(
    tmp_path: Path, report: Report, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "out"
    rename = Path.rename
    barrier = Barrier(2)

    def publish_at_the_same_time(path: Path, destination: Path) -> Path:
        barrier.wait(timeout=10)
        return rename(path, destination)

    monkeypatch.setattr(Path, "rename", publish_at_the_same_time)
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(export_report, report, target)
        second = executor.submit(export_report, report, target)
        first.result(timeout=15)
        second.result(timeout=15)

    assert (target / "report.json").read_bytes() == report_json(report)
    assert list(tmp_path.glob(".dategate-export-*")) == []


def test_write_failure_does_not_publish_a_partial_export(
    tmp_path: Path, report: Report, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "out"
    write_bytes = Path.write_bytes

    def fail_on_last_file(path: Path, data: bytes) -> int:
        if path.name == "execution.json":
            raise OSError("simulated write failure")
        return write_bytes(path, data)

    monkeypatch.setattr(Path, "write_bytes", fail_on_last_file)

    with pytest.raises(OSError, match="simulated write failure"):
        export_report(report, target, execution=_EXECUTION)

    assert not target.exists()
    assert list(tmp_path.glob(".dategate-export-*")) == []
