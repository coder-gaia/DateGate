from hashlib import sha256
from io import BytesIO

import pytest

from dategate.csv_reader import CsvInputError, RawCsv, RawRecord, read_csv


def read(
    payload: bytes,
    *,
    delimiter: str = ";",
    max_records: int = 10,
    max_columns: int = 10,
) -> RawCsv:
    return read_csv(
        BytesIO(payload),
        filename="clientes.csv",
        delimiter=delimiter,
        max_bytes=max(len(payload), 1),
        max_records=max_records,
        max_columns=max_columns,
    )


def test_preserves_utf8_source_values_and_physical_line_ranges() -> None:
    payload = (
        '\ufeffid;"nome";nota\r\n0001;"Jaqueline; Müller";"um\r\ndois\ntrês\rquatro ""cinco"""\n'
        "0002;;\r0003; Alê ;fim"
    ).encode()

    result = read(payload, max_records=3, max_columns=3)

    assert result == RawCsv(
        ("id", "nome", "nota"),
        (
            RawRecord(
                1,
                2,
                5,
                ("0001", "Jaqueline; Müller", 'um\r\ndois\ntrês\rquatro "cinco"'),
            ),
            RawRecord(2, 6, 6, ("0002", "", "")),
            RawRecord(3, 7, 7, ("0003", " Alê ", "fim")),
        ),
        sha256(payload).hexdigest(),
    )


def test_supports_regex_metacharacters_as_delimiters_and_multiline_headers() -> None:
    result = read(b'"source\nname"]id\r\n"first]field"]0001\n', delimiter="]")

    assert result.headers == ("source\nname", "id")
    assert result.records == (RawRecord(1, 3, 3, ("first]field", "0001")),)


def test_allows_header_only_and_explicitly_quoted_empty_fields() -> None:
    assert read(b"id\n").records == ()
    assert read(b'id\n""').records == (RawRecord(1, 2, 2, ("",)),)


def test_accepts_fields_larger_than_the_standard_csv_parser_default() -> None:
    raw_value = "a" * (256 * 1024) + '\r\n"b"'
    escaped = raw_value.replace('"', '""')

    assert read(f'id\n"{escaped}"'.encode()).records == (
        RawRecord(1, 2, 3, (raw_value,)),
    )


@pytest.mark.parametrize(
    ("payload", "code", "lines"),
    [
        (b"", "missing_header", (None, None)),
        (b"\xef\xbb\xbf", "missing_header", (None, None)),
        (b"\n", "empty_header", (1, 1)),
        (b"id; \n", "empty_header", (1, 1)),
        (b'id;"id"\n', "duplicate_header", (1, 1)),
        (b"id;name\n1\n", "row_width", (2, 2)),
        (b"id;name\n1;n;extra\n", "row_width", (2, 2)),
        (b"id\n\n", "row_width", (2, 2)),
        (b'id;name\n"x\r\ny"\n', "row_width", (2, 3)),
        (b'id;name\n1;"a', "malformed_csv", (2, 2)),
        (b'id;name\n1;a"x\n', "malformed_csv", (2, 2)),
        (b'id;name\n1;"a" \n', "malformed_csv", (2, 2)),
        (b'id;name\n"x\ny";a"b\n', "malformed_csv", (2, 3)),
        (b"id;name\n1;\xff", "invalid_encoding", (None, None)),
    ],
)
def test_reports_input_errors_with_source_context(
    payload: bytes, code: str, lines: tuple[int | None, int | None]
) -> None:
    with pytest.raises(CsvInputError, match="clientes.csv") as raised:
        read(payload)

    error = raised.value
    assert error.filename == "clientes.csv"
    assert error.code == code
    assert (error.line_start, error.line_end) == lines


def test_limits_read_before_decoding_or_consuming_the_rest_of_the_source() -> None:
    source = BytesIO(b"id\n\xff" + b"x" * 500)

    with pytest.raises(CsvInputError) as raised:
        read_csv(
            source,
            filename="clientes.csv",
            delimiter=";",
            max_bytes=3,
            max_records=1,
            max_columns=1,
        )

    assert source.tell() == 4
    assert raised.value.code == "byte_limit"


def test_reads_to_eof_when_a_binary_source_returns_short_chunks() -> None:
    class ShortReads(BytesIO):
        def read(self, size: int | None = -1, /) -> bytes:
            assert size is not None and size > 0
            return super().read(min(size, 2))

    payload = "id;nome\r\n0001;Alê\r\n".encode()

    result = read_csv(
        ShortReads(payload),
        filename="clientes.csv",
        delimiter=";",
        max_bytes=len(payload),
        max_records=1,
        max_columns=2,
    )

    assert result.records == (RawRecord(1, 2, 2, ("0001", "Alê")),)


def test_reports_an_unreadable_binary_source() -> None:
    source = BytesIO(b"id")
    source.close()

    with pytest.raises(CsvInputError) as raised:
        read_csv(
            source,
            filename="clientes.csv",
            delimiter=";",
            max_bytes=2,
            max_records=1,
            max_columns=1,
        )

    assert raised.value.code == "unreadable_file"


@pytest.mark.parametrize(
    ("payload", "max_records", "max_columns", "code", "line"),
    [
        (b"id;x;y\n", 2, 2, "column_limit", 1),
        (b"id;x\n1;a;extra\n", 2, 2, "column_limit", 2),
        (b"id\n1\n2\n", 1, 1, "record_limit", 3),
    ],
)
def test_rejects_the_first_excess_record_or_column(
    payload: bytes, max_records: int, max_columns: int, code: str, line: int
) -> None:
    with pytest.raises(CsvInputError) as raised:
        read(payload, max_records=max_records, max_columns=max_columns)

    assert raised.value.code == code
    assert raised.value.line_start == line


@pytest.mark.parametrize("delimiter", ["", "ab", '"', "\n", "\r", "\0"])
def test_rejects_invalid_delimiters(delimiter: str) -> None:
    with pytest.raises(ValueError, match="delimitador"):
        read(b"id", delimiter=delimiter)


@pytest.mark.parametrize(
    ("max_bytes", "max_records", "max_columns"), [(0, 1, 1), (1, -1, 1), (1, 1, 0)]
)
def test_rejects_invalid_limits_before_reading(
    max_bytes: int, max_records: int, max_columns: int
) -> None:
    source = BytesIO(b"id")

    with pytest.raises(ValueError, match="positivos"):
        read_csv(
            source,
            filename="clientes.csv",
            delimiter=";",
            max_bytes=max_bytes,
            max_records=max_records,
            max_columns=max_columns,
        )

    assert source.tell() == 0
