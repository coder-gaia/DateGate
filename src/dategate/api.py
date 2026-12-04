"""API HTTP local do DateGate."""

import logging
from importlib.metadata import version

from fastapi import FastAPI, Request, Response
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.formparsers import MultiPartException
from starlette.requests import ClientDisconnect

from dategate.api_uploads import (
    INVALID_MULTIPART_MESSAGE,
    UploadTooLarge,
    ValidationUploads,
    receive_uploads,
)
from dategate.config import BatchConfig, Limits
from dategate.csv_reader import CsvInputError
from dategate.report import Report, canonical_json, report_json
from dategate.validation import validate_batch

app = FastAPI(title="DateGate", version=version("dategate"))
_LOGGER = logging.getLogger(__name__)
_SERVER_LIMITS = Limits()


class ApiError(BaseModel):
    code: str
    message: str


class _InvalidConfig(ValueError):
    pass


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/validate",
    response_model=Report,
    responses={
        400: {"model": ApiError, "description": "Multipart ausente ou malformado."},
        413: {"model": ApiError, "description": "Limite de bytes excedido."},
        422: {
            "model": ApiError,
            "description": "Configuração ou estrutura de CSV inválida.",
        },
        500: {"model": ApiError, "description": "Erro interno de validação."},
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["customers", "orders", "rules"],
                        "properties": {
                            "customers": {"type": "string", "format": "binary"},
                            "orders": {"type": "string", "format": "binary"},
                            "rules": {
                                "type": "string",
                                "description": "Configuração JSON em UTF-8.",
                            },
                        },
                    },
                },
            },
        },
    },
)
async def validate(request: Request) -> Response:
    """Valida dois CSVs e devolve o mesmo relatório canônico da CLI."""
    server_limits = _SERVER_LIMITS
    try:
        async with receive_uploads(
            request, max_file_bytes=server_limits.max_bytes
        ) as uploads:
            body = await run_in_threadpool(_validate_uploads, uploads, server_limits)
    except UploadTooLarge as error:
        return _error_response(413, error.code, error.message)
    except (MultiPartException, ClientDisconnect):
        return _error_response(400, "invalid_multipart", INVALID_MULTIPART_MESSAGE)
    except _InvalidConfig as error:
        return _error_response(422, "invalid_config", str(error))
    except CsvInputError as error:
        if error.code == "unreadable_file":
            return _internal_error()
        status = 413 if error.code == "byte_limit" else 422
        return _error_response(status, error.code, str(error))
    except Exception:
        return _internal_error()
    return Response(body, media_type="application/json")


def _validate_uploads(uploads: ValidationUploads, ceiling: Limits) -> bytes:
    try:
        config = BatchConfig.model_validate_json(uploads.rules)
    except ValidationError as error:
        problem = error.errors(
            include_input=False, include_context=False, include_url=False
        )[0]
        field = ".".join(map(str, problem["loc"])) or "rules"
        raise _InvalidConfig(
            f"Configuração inválida em {field}. {problem['msg']}"
        ) from error

    limits = config.limits
    if (
        limits.max_bytes > ceiling.max_bytes
        or limits.max_records > ceiling.max_records
        or limits.max_columns > ceiling.max_columns
    ):
        raise _InvalidConfig(
            "Os limites da configuração excedem os limites permitidos pela API."
        )

    return report_json(validate_batch(uploads.customers, uploads.orders, config))


def _error_response(status: int, code: str, message: str) -> Response:
    body = ApiError(code=code, message=message)
    return Response(
        canonical_json(body.model_dump()),
        status_code=status,
        media_type="application/json",
    )


def _internal_error() -> Response:
    _LOGGER.exception("Falha interna na validação do lote.")
    return _error_response(500, "internal_error", "Falha interna na validação do lote.")
