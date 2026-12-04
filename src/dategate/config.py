"""Configuração declarativa da ingestão de clientes e pedidos."""

from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


def _require_text(value: str) -> str:
    if not value.strip():
        raise ValueError("Informe um valor com texto.")
    return value


type NonBlankText = Annotated[str, AfterValidator(_require_text)]


class _ConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class _ColumnMapping(_ConfigModel):
    @model_validator(mode="after")
    def validate_distinct_headers(self) -> Self:
        headers = self.model_dump(exclude_none=True).values()
        if len(headers) != len(set(headers)):
            raise ValueError("Cada campo deve indicar um cabeçalho de origem distinto.")
        return self


class CustomerColumns(_ColumnMapping):
    customer_id: NonBlankText
    name: NonBlankText
    email: NonBlankText | None = None


class OrderColumns(_ColumnMapping):
    order_id: NonBlankText
    customer_id: NonBlankText
    ordered_at: NonBlankText
    amount: NonBlankText


class CsvInput(_ConfigModel):
    delimiter: Literal[",", ";", "\t", "|"]
    extra_columns: Literal["reject", "preserve"]
    trim_whitespace: bool = False
    null_markers: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_null_markers(self) -> Self:
        if len(set(self.null_markers)) != len(self.null_markers):
            raise ValueError("Os marcadores de nulo devem ser distintos.")
        if self.trim_whitespace and any(
            marker != marker.strip() for marker in self.null_markers
        ):
            raise ValueError(
                "Marcadores de nulo com remoção de espaços devem vir sem espaços externos."
            )
        return self


class CustomerInput(CsvInput):
    columns: CustomerColumns


class OrderInput(CsvInput):
    columns: OrderColumns
    date_format: Literal["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"]
    decimal_separator: Literal[".", ","]
    decimal_places: int = Field(ge=0, le=18)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


class Limits(_ConfigModel):
    max_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    max_records: int = Field(default=10_000, gt=0)
    max_columns: int = Field(default=30, gt=0)


class BatchConfig(_ConfigModel):
    rules_version: NonBlankText
    customers: CustomerInput
    orders: OrderInput
    limits: Limits = Field(default_factory=Limits)


def load_config(path: Path) -> BatchConfig:
    """Carrega e valida a configuração JSON do lote."""
    return BatchConfig.model_validate_json(path.read_bytes())
