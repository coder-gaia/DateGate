import json
from pathlib import Path
from shutil import copytree

import pytest

from dategate.demo import DemoExpectationError, generate_demo
from dategate.report import Report, canonical_json


def test_demo_publishes_deterministic_manifest_and_downloads(tmp_path: Path) -> None:
    output = tmp_path / "relatórios da demonstração"

    manifest = generate_demo(Path.cwd(), output)
    document = json.loads(manifest.read_bytes())

    assert manifest == output / "manifest.json"
    assert manifest.read_bytes() == canonical_json(document)
    assert document["schema_version"] == "1.0.0"
    assert [batch["id"] for batch in document["batches"]] == ["valid", "inconsistent"]
    expected_files = {manifest}
    for batch in document["batches"]:
        report_path = batch["report"]
        directory = f"batches/{batch['report_id']}"
        assert report_path == f"{directory}/report.json"
        report = Report.model_validate_json((output / report_path).read_bytes())
        assert report.report_id == batch["report_id"]
        assert batch["downloads"] == {
            "customers_accepted": f"{directory}/customers.accepted.csv",
            "orders_accepted": f"{directory}/orders.accepted.csv",
            "customers_rejected": f"{directory}/customers.rejected.csv",
            "orders_rejected": f"{directory}/orders.rejected.csv",
            "issues": f"{directory}/issues.csv",
        }
        expected_files.add(output / report_path)
        expected_files.update(output / path for path in batch["downloads"].values())

    files = {path for path in output.rglob("*") if path.is_file()}
    assert files == expected_files
    previous = {path: path.read_bytes() for path in files}

    assert generate_demo(Path.cwd(), output) == manifest
    assert {path: path.read_bytes() for path in files} == previous


@pytest.mark.parametrize(
    ("original", "replacement", "reason"),
    [
        (b"0107;0030;", b"0107;9999;", "contagens"),
        (b"31/02/2026;10,999", b"04/12/2026;10,999", "problemas"),
    ],
)
def test_demo_rejects_drift_before_writing_any_outputs(
    tmp_path: Path, original: bytes, replacement: bytes, reason: str
) -> None:
    source = Path.cwd()
    root = tmp_path / "samples"
    copytree(source / "examples", root / "examples")
    copytree(source / "rules", root / "rules")
    orders = root / "examples" / "inconsistent" / "orders.csv"
    original_csv = orders.read_bytes()
    assert original in original_csv
    orders.write_bytes(original_csv.replace(original, replacement))

    output = tmp_path / "reports"
    output.mkdir()
    prior_manifest = output / "manifest.json"
    prior_manifest.write_bytes(b'{"previous":true}')

    with pytest.raises(DemoExpectationError, match=f"inconsistent.*{reason}"):
        generate_demo(root, output)

    assert list(output.iterdir()) == [prior_manifest]
    assert prior_manifest.read_bytes() == b'{"previous":true}'


def test_demo_leaves_previous_manifest_when_an_export_conflicts(tmp_path: Path) -> None:
    output = tmp_path / "reports"
    manifest = generate_demo(Path.cwd(), output)
    batches = json.loads(manifest.read_bytes())["batches"]
    conflicting_file = output / batches[1]["downloads"]["issues"]
    conflicting_file.write_bytes(b"different file")
    manifest.write_bytes(b'{"previous":true}')

    with pytest.raises(FileExistsError):
        generate_demo(Path.cwd(), output)

    assert manifest.read_bytes() == b'{"previous":true}'
    assert conflicting_file.read_bytes() == b"different file"
    assert not list(output.glob(".manifest-*.tmp"))
