import re
from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from typing import BinaryIO

_READ_CHUNK_SIZE = 64 * 1024


@dataclass(frozen=True, slots=True)
class RawRecord:
    index: int
    line_start: int
    line_end: int
    values: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RawCsv:
    headers: tuple[str, ...]
    records: tuple[RawRecord, ...]
    sha256: str


class CsvInputError(ValueError):
    def __init__(
        self,
        filename: str,
        code: str,
        message: str,
        *,
        line_start: int | None = None,
        line_end: int | None = None,
    ) -> None:
        self.filename = filename
        self.code = code
        self.message = message
        self.line_start = line_start
        self.line_end = line_end

        location = filename
        if line_start is not None:
            location += f":{line_start}"
            if line_end is not None and line_end != line_start:
                location += f"–{line_end}"
        super().__init__(f"{location}: {message}")


def read_csv(
    source: BinaryIO,
    *,
    filename: str,
    delimiter: str,
    max_bytes: int,
    max_records: int,
    max_columns: int,
) -> RawCsv:
    """Read a bounded UTF-8 CSV from the source's current position."""
    if len(delimiter) != 1 or delimiter in '\r\n\0"':
        raise ValueError(
            "O delimitador deve ser um único caractere diferente de aspas, NUL, CR e LF."
        )
    if min(max_bytes, max_records, max_columns) < 1:
        raise ValueError(
            "Os limites de bytes, registros e colunas devem ser positivos."
        )

    payload = _read_payload(source, filename, max_bytes)
    try:
        content = payload.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise CsvInputError(
            filename, "invalid_encoding", "O arquivo deve usar UTF-8."
        ) from error

    rows = _read_rows(content, filename, delimiter, max_records, max_columns)
    header = next(rows, None)
    if header is None:
        raise CsvInputError(filename, "missing_header", "Cabeçalho ausente.")

    line_start, line_end, headers = header
    if not headers or any(not column.strip() for column in headers):
        raise CsvInputError(
            filename,
            "empty_header",
            "O cabeçalho contém uma coluna sem nome.",
            line_start=line_start,
            line_end=line_end,
        )
    if len(set(headers)) != len(headers):
        raise CsvInputError(
            filename,
            "duplicate_header",
            "O cabeçalho contém nomes de coluna duplicados.",
            line_start=line_start,
            line_end=line_end,
        )

    records = []
    for index, (line_start, line_end, values) in enumerate(rows, start=1):
        if len(values) != len(headers):
            raise CsvInputError(
                filename,
                "row_width",
                f"O registro {index} contém {len(values)} colunas, mas o cabeçalho define {len(headers)}.",
                line_start=line_start,
                line_end=line_end,
            )
        records.append(RawRecord(index, line_start, line_end, values))

    return RawCsv(headers, tuple(records), sha256(payload).hexdigest())


def _read_payload(source: BinaryIO, filename: str, max_bytes: int) -> bytearray:
    payload = bytearray()
    while True:
        bytes_left = max_bytes - len(payload)
        try:
            chunk = source.read(min(_READ_CHUNK_SIZE, bytes_left + 1))
        except (OSError, ValueError) as error:
            raise CsvInputError(
                filename, "unreadable_file", "Não foi possível ler o arquivo."
            ) from error
        if chunk is None:
            raise CsvInputError(
                filename, "unreadable_file", "A leitura do arquivo foi interrompida."
            )
        if not chunk:
            return payload
        if len(chunk) > bytes_left:
            raise CsvInputError(
                filename,
                "byte_limit",
                f"O arquivo excede o limite de {max_bytes} bytes.",
            )
        payload.extend(chunk)


def _read_rows(
    content: str, filename: str, delimiter: str, max_records: int, max_columns: int
) -> Iterator[tuple[int, int, tuple[str, ...]]]:
    escaped_delimiter = re.escape(delimiter)
    # Possessive repeats keep field matching linear on malformed input with many quotes.
    field_pattern = re.compile(
        r'(?:"(?P<quoted>[^"]*+(?:""[^"]*+)*+)"'
        rf'|(?P<plain>[^{escaped_delimiter}"\r\n]*+))'
        rf"(?P<separator>{escaped_delimiter}|\r\n|[\r\n]|\Z)"
    )
    offset = 0
    line = 1
    index = 0

    while offset < len(content):
        line_start = line
        if index > max_records:
            raise CsvInputError(
                filename,
                "record_limit",
                f"O arquivo excede o limite de {max_records} registros.",
                line_start=line_start,
            )
        values: list[str] = []
        while True:
            if len(values) >= max_columns:
                raise CsvInputError(
                    filename,
                    "column_limit",
                    f"A linha excede o limite de {max_columns} colunas.",
                    line_start=line_start,
                    line_end=line,
                )
            match = field_pattern.match(content, offset)
            if match is None:
                raise CsvInputError(
                    filename,
                    "malformed_csv",
                    "As aspas do campo estão ausentes ou em uma posição inválida.",
                    line_start=line_start,
                    line_end=line,
                )

            offset = match.end()
            separator = match["separator"]
            quoted = match["quoted"]
            if quoted is not None:
                line += quoted.count("\r") + quoted.count("\n") - quoted.count("\r\n")
                values.append(quoted.replace('""', '"'))
            else:
                plain = match["plain"]
                # A blank physical line has zero fields. Delimited empty fields still count.
                if values or plain or separator == delimiter:
                    values.append(plain)

            if separator != delimiter:
                break

        yield line_start, line, tuple(values)
        index += 1
        if separator:
            line += 1
