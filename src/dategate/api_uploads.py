"""Leitura limitada do multipart usado pela API local."""

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from dataclasses import dataclass
from ntpath import basename

from python_multipart.multipart import parse_options_header
from starlette.datastructures import Headers, UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.requests import Request

from dategate.ingestion import CsvSource

_RULES_MAX_BYTES = 64 * 1024
_MULTIPART_OVERHEAD_BYTES = 64 * 1024
_FILE_FIELDS = {"customers", "orders"}
_EXPECTED_FIELDS = _FILE_FIELDS | {"rules"}
INVALID_MULTIPART_MESSAGE = (
    "Envie customers e orders como arquivos e rules como texto JSON, uma vez cada."
)


class UploadTooLarge(MultiPartException):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class ValidationUploads:
    customers: CsvSource
    orders: CsvSource
    rules: bytes


class _ValidationMultipartParser(MultiPartParser):
    def __init__(
        self,
        headers: Headers,
        stream: AsyncGenerator[bytes, None],
        *,
        max_file_bytes: int,
    ) -> None:
        super().__init__(
            headers, stream, max_files=2, max_fields=1, max_part_size=_RULES_MAX_BYTES
        )
        self.max_file_bytes = max_file_bytes
        self.rules = b""
        self.complete = False
        self._seen: set[str] = set()
        self._part_bytes = 0

    def on_part_begin(self) -> None:
        super().on_part_begin()
        self._part_bytes = 0

    def on_headers_finished(self) -> None:
        disposition, _ = parse_options_header(self._current_part.content_disposition)
        if disposition != b"form-data":
            raise MultiPartException(INVALID_MULTIPART_MESSAGE)
        super().on_headers_finished()
        name = self._current_part.field_name
        is_file = self._current_part.file is not None
        if (
            name in self._seen
            or name not in _EXPECTED_FIELDS
            or is_file != (name in _FILE_FIELDS)
        ):
            raise MultiPartException(INVALID_MULTIPART_MESSAGE)
        self._seen.add(name)

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        self._part_bytes += end - start
        if self._current_part.file is not None:
            if self._part_bytes > self.max_file_bytes:
                raise UploadTooLarge(
                    "byte_limit", "O arquivo CSV excede o limite de bytes."
                )
        elif self._part_bytes > _RULES_MAX_BYTES:
            raise UploadTooLarge(
                "rules_byte_limit", "O campo rules excede o limite de bytes."
            )
        super().on_part_data(data, start, end)

    def on_part_end(self) -> None:
        if self._current_part.field_name == "rules":
            self.rules = bytes(self._current_part.data)
        super().on_part_end()

    def on_end(self) -> None:
        self.complete = True


def _request_too_large() -> UploadTooLarge:
    return UploadTooLarge(
        "request_byte_limit", "O corpo da requisição excede o limite de bytes."
    )


def _check_headers(headers: Headers, max_request_bytes: int) -> None:
    media_type, parameters = parse_options_header(headers.get("content-type"))
    boundary = parameters.get(b"boundary", b"")
    if media_type.lower() != b"multipart/form-data" or not 1 <= len(boundary) <= 70:
        raise MultiPartException(INVALID_MULTIPART_MESSAGE)

    declared_length = headers.get("content-length")
    if declared_length is not None:
        try:
            length = int(declared_length)
        except ValueError as error:
            raise MultiPartException("Content-Length inválido.") from error
        if length < 0:
            raise MultiPartException("Content-Length inválido.")
        if length > max_request_bytes:
            raise _request_too_large()


async def _bounded_body(
    request: Request, max_bytes: int
) -> AsyncGenerator[bytes, None]:
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > max_bytes:
            raise _request_too_large()
        yield chunk


def _csv_source(upload: str | UploadFile) -> CsvSource:
    if not isinstance(upload, UploadFile):
        raise MultiPartException(INVALID_MULTIPART_MESSAGE)
    filename = basename(upload.filename or "")
    if (
        not filename.strip()
        or filename in {".", ".."}
        or any(ord(char) < 32 for char in filename)
    ):
        raise MultiPartException("Informe um nome de arquivo CSV válido.")
    return CsvSource(filename, upload.file)


@asynccontextmanager
async def receive_uploads(
    request: Request, *, max_file_bytes: int
) -> AsyncIterator[ValidationUploads]:
    max_request_bytes = (
        2 * max_file_bytes + _RULES_MAX_BYTES + _MULTIPART_OVERHEAD_BYTES
    )
    _check_headers(request.headers, max_request_bytes)
    parser = _ValidationMultipartParser(
        request.headers,
        _bounded_body(request, max_request_bytes),
        max_file_bytes=max_file_bytes,
    )
    # Starlette fecha os spools em caso de falha durante parse(). Após sucesso, este escopo os possui.
    form = await parser.parse()
    with ExitStack() as resources:
        for item in form.values():
            if isinstance(item, UploadFile):
                resources.callback(item.file.close)
        if not parser.complete or form.keys() != _EXPECTED_FIELDS:
            raise MultiPartException(INVALID_MULTIPART_MESSAGE)
        yield ValidationUploads(
            _csv_source(form["customers"]), _csv_source(form["orders"]), parser.rules
        )
