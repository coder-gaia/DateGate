from pathlib import Path

from dategate.config import load_config
from dategate.report import Report, report_json
from dategate.validation import validate_batch

ROOT = Path(__file__).resolve().parents[2]


def test_shared_report_fixture_matches_the_engine() -> None:
    example = ROOT / "examples" / "valid"
    fixture = ROOT / "shared" / "fixtures" / "report.v1.json"

    actual = validate_batch(
        example / "customers.csv",
        example / "orders.csv",
        load_config(ROOT / "rules" / "customers-orders.v1.json"),
    )
    expected = Report.model_validate_json(fixture.read_bytes())

    assert report_json(actual) == report_json(expected)
