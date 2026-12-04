import asyncio
import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from tempfile import SpooledTemporaryFile

import pytest
from fastapi.testclient import TestClient
from starlette import formparsers
from starlette.types import Message, Scope

import dategate.api as api
from dategate import api_uploads
from dategate.api import app
from dategate.config import Limits

_ROOT = Path(__file__).resolve().parents[2]
_RULES = _ROOT / "rules/customers-orders.v1.json"
_CUSTOMERS = b"id_cliente;nome;contato\n0001;Ana;N/A\n"
_ORDERS = b"pedido;cliente;data;total\n0101;0001;04/12/2026;12,30\n"
_BOUNDARY = b"dategate-test"
_CONTENT_TYPE = b"multipart/form-data; boundary=" + _BOUNDARY

type _Part = tuple[str, str | None, bytes]


def _rules_for_limits(**limits: int) -> bytes:
    body = json.loads(_RULES.read_bytes())
    body["limits"] = limits
    return json.dumps(body).encode()


def _parts(*, rules: bytes | None = None, customers: bytes = _CUSTOMERS) -> list[_Part]:
    return [
        ("customers", "customers.csv", customers),
        ("orders", "orders.csv", _ORDERS),
        ("rules", None, _RULES.read_bytes() if rules is None else rules),
    ]


def _multipart(parts: Sequence[_Part], *, complete: bool = True) -> bytes:
    body = bytearray()
    for name, filename, content in parts:
        body.extend(b"--" + _BOUNDARY + b"\r\n")
        body.extend(_disposition(name, filename))
        body.extend(content + b"\r\n")
    body.extend(b"--" + _BOUNDARY + (b"--\r\n" if complete else b"\r\n"))
    return bytes(body)


def _disposition(name: str, filename: str | None) -> bytes:
    disposition = f'Content-Disposition: form-data; name="{name}"'
    if filename is not None:
        disposition += f'; filename="{filename}"'
    return disposition.encode() + b"\r\n\r\n"


async def _request_chunks(
    chunks: Sequence[bytes],
    *,
    content_length: int | None = None,
    disconnect: bool = False,
) -> tuple[int, dict[str, object], int]:
    headers = [(b"content-type", _CONTENT_TYPE)]
    if content_length is None:
        headers.append((b"transfer-encoding", b"chunked"))
    else:
        headers.append((b"content-length", str(content_length).encode()))
    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/validate",
        "root_path": "",
        "query_string": b"",
        "headers": headers,
    }
    received = 0
    response: list[Message] = []

    async def receive() -> Message:
        nonlocal received
        if received == len(chunks):
            return {"type": "http.disconnect"}
        chunk = chunks[received]
        received += 1
        return {
            "type": "http.request",
            "body": chunk,
            "more_body": disconnect or received < len(chunks),
        }

    async def send(message: Message) -> None:
        response.append(message)

    await app(scope, receive, send)
    return int(response[0]["status"]), json.loads(response[1]["body"]), received


@pytest.fixture
def uploads(monkeypatch: pytest.MonkeyPatch) -> list[SpooledTemporaryFile[bytes]]:
    opened: list[SpooledTemporaryFile[bytes]] = []

    def track(*, max_size: int) -> SpooledTemporaryFile[bytes]:
        file = SpooledTemporaryFile(max_size=max_size, mode="w+b")
        opened.append(file)
        return file

    monkeypatch.setattr(formparsers, "SpooledTemporaryFile", track)
    monkeypatch.setattr(api_uploads._ValidationMultipartParser, "spool_max_size", 8)
    return opened


def test_health_reports_ready() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(("batch", "exit_code"), [("valid", 0), ("inconsistent", 1)])
def test_http_report_matches_cli_bytes(
    batch: str,
    exit_code: int,
    tmp_path: Path,
    uploads: list[SpooledTemporaryFile[bytes]],
) -> None:
    examples = _ROOT / "examples" / batch
    customers = examples / "customers.csv"
    orders = examples / "orders.csv"
    executable = Path(sys.executable).with_name(
        "dategate.exe" if os.name == "nt" else "dategate"
    )
    run = subprocess.run(
        [
            str(executable),
            "validate",
            "--customers",
            str(customers),
            "--orders",
            str(orders),
            "--rules",
            str(_RULES),
            "--output",
            str(tmp_path),
        ],
        capture_output=True,
        check=False,
    )
    assert run.returncode == exit_code, run.stderr
    (report_path,) = tmp_path.glob("run-*/report.json")

    body = _multipart(
        [
            ("customers", r"C:\private\customers.csv", customers.read_bytes()),
            ("orders", "/private/orders.csv", orders.read_bytes()),
            ("rules", None, _RULES.read_bytes()),
        ]
    )
    with TestClient(app) as client:
        response = client.post(
            "/validate", content=body, headers={"Content-Type": _CONTENT_TYPE.decode()}
        )

    assert response.status_code == 200
    assert response.content == report_path.read_bytes()
    assert len(uploads) == 2 and all(upload.closed for upload in uploads)


@pytest.mark.parametrize(
    "mutation",
    ["missing", "duplicate", "unexpected", "rules_file", "truncated", "filename"],
)
def test_invalid_multipart_is_a_client_error(
    mutation: str, uploads: list[SpooledTemporaryFile[bytes]]
) -> None:
    parts = _parts()
    if mutation == "missing":
        parts.pop(1)
    elif mutation == "duplicate":
        parts[1] = ("customers", "second.csv", _CUSTOMERS)
    elif mutation == "unexpected":
        parts[1] = ("other", "orders.csv", _ORDERS)
    elif mutation == "rules_file":
        parts[2] = ("rules", "rules.json", _RULES.read_bytes())
    elif mutation == "filename":
        parts[0] = ("customers", "privado/..", _CUSTOMERS)

    with TestClient(app) as client:
        response = client.post(
            "/validate",
            content=_multipart(parts, complete=mutation != "truncated"),
            headers={"Content-Type": _CONTENT_TYPE.decode()},
        )

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_multipart"
    assert uploads and all(upload.closed for upload in uploads)


@pytest.mark.parametrize(
    "limits",
    [{"max_bytes": 5 * 1024 * 1024 + 1}, {"max_records": 10_001}, {"max_columns": 31}],
)
def test_rejects_rules_above_server_ceiling(limits: dict[str, int]) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/validate",
            data={"rules": _rules_for_limits(**limits).decode()},
            files={
                "customers": ("customers.csv", _CUSTOMERS),
                "orders": ("orders.csv", _ORDERS),
            },
        )

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_config"


@pytest.mark.parametrize(
    ("rules", "customers", "status", "code"),
    [
        (b"{broken", _CUSTOMERS, 422, "invalid_config"),
        (
            _RULES.read_bytes().replace(b"customers-orders.v1", b"\xff"),
            _CUSTOMERS,
            422,
            "invalid_config",
        ),
        (_RULES.read_bytes(), b"nome\nAna\n", 422, "missing_columns"),
        (_rules_for_limits(max_bytes=32), _CUSTOMERS, 413, "byte_limit"),
        (
            _rules_for_limits(max_records=1),
            _CUSTOMERS + b"0002;Bia;N/A\n",
            422,
            "record_limit",
        ),
        (_rules_for_limits(max_columns=2), _CUSTOMERS, 422, "column_limit"),
    ],
)
def test_bad_inputs_return_the_right_status_and_close_uploads(
    rules: bytes,
    customers: bytes,
    status: int,
    code: str,
    uploads: list[SpooledTemporaryFile[bytes]],
) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/validate",
            content=_multipart(_parts(rules=rules, customers=customers)),
            headers={"Content-Type": _CONTENT_TYPE.decode()},
        )

    assert response.status_code == status
    assert response.json()["code"] == code
    assert len(uploads) == 2 and all(upload.closed for upload in uploads)


def test_streamed_csv_is_accepted_at_the_byte_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    max_bytes = 128
    monkeypatch.setattr(api, "_SERVER_LIMITS", Limits(max_bytes=max_bytes))
    customers = _CUSTOMERS[:-1] + b" " * (max_bytes - len(_CUSTOMERS)) + b"\n"
    body = _multipart(
        _parts(rules=_rules_for_limits(max_bytes=max_bytes), customers=customers)
    )

    status, _, reads = asyncio.run(
        _request_chunks([body[:130], body[130:255], body[255:]])
    )

    assert status == 200
    assert reads == 3


def test_stops_reading_stream_when_one_file_crosses_its_limit(
    monkeypatch: pytest.MonkeyPatch, uploads: list[SpooledTemporaryFile[bytes]]
) -> None:
    monkeypatch.setattr(api, "_SERVER_LIMITS", Limits(max_bytes=128))
    header = b"--" + _BOUNDARY + b"\r\n" + _disposition("customers", "c.csv")
    status, payload, reads = asyncio.run(
        _request_chunks([header + b"x" * 128, b"x", b"unused"])
    )

    assert (status, payload["code"], reads) == (413, "byte_limit", 2)
    assert len(uploads) == 1 and uploads[0].closed


def test_total_byte_limit_counts_actual_stream_even_with_small_declared_length(
    monkeypatch: pytest.MonkeyPatch, uploads: list[SpooledTemporaryFile[bytes]]
) -> None:
    monkeypatch.setattr(api, "_SERVER_LIMITS", Limits(max_bytes=128))
    header = b"--" + _BOUNDARY + b"\r\n" + _disposition("customers", "c.csv")
    chunks = [header + b"x" * 16, b"x" * (256 + 2 * 64 * 1024), b"unused"]
    status, payload, reads = asyncio.run(_request_chunks(chunks, content_length=100))

    assert (status, payload["code"], reads) == (413, "request_byte_limit", 2)
    assert len(uploads) == 1 and uploads[0].closed


def test_rejects_declared_oversize_before_reading_body() -> None:
    status, payload, reads = asyncio.run(
        _request_chunks([b"unused"], content_length=20 * 1024 * 1024)
    )

    assert (status, payload["code"], reads) == (413, "request_byte_limit", 0)


def test_closes_upload_when_the_client_disconnects(
    uploads: list[SpooledTemporaryFile[bytes]],
) -> None:
    header = b"--" + _BOUNDARY + b"\r\n" + _disposition("customers", "c.csv")
    status, payload, reads = asyncio.run(
        _request_chunks([header + _CUSTOMERS], disconnect=True)
    )

    assert (status, payload["code"], reads) == (400, "invalid_multipart", 1)
    assert len(uploads) == 1 and uploads[0].closed


def test_oversized_rules_are_a_byte_error() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/validate",
            content=_multipart(_parts(rules=b"x" * (64 * 1024 + 1))),
            headers={"Content-Type": _CONTENT_TYPE.decode()},
        )

    assert response.status_code == 413
    assert response.json()["code"] == "rules_byte_limit"


def test_internal_error_hides_diagnostics_and_closes_uploads(
    monkeypatch: pytest.MonkeyPatch, uploads: list[SpooledTemporaryFile[bytes]]
) -> None:
    def fail(*args: object) -> None:
        raise RuntimeError("unexpected private diagnostic")

    monkeypatch.setattr(api, "validate_batch", fail)
    with TestClient(app) as client:
        response = client.post(
            "/validate",
            content=_multipart(_parts()),
            headers={"Content-Type": _CONTENT_TYPE.decode()},
        )

    assert response.status_code == 500
    assert response.json() == {
        "code": "internal_error",
        "message": "Falha interna na validação do lote.",
    }
    assert len(uploads) == 2 and all(upload.closed for upload in uploads)


def test_openapi_describes_upload_and_response_contract() -> None:
    with TestClient(app) as client:
        operation = client.get("/openapi.json").json()["paths"]["/validate"]["post"]

    schema = operation["requestBody"]["content"]["multipart/form-data"]["schema"]
    assert set(schema["required"]) == {"customers", "orders", "rules"}
    assert schema["properties"]["customers"]["format"] == "binary"
    assert schema["properties"]["orders"]["format"] == "binary"
    assert schema["properties"]["rules"]["type"] == "string"
    assert set(operation["responses"]) == {"200", "400", "413", "422", "500"}
    assert operation["responses"]["200"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/Report")
