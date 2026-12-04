"""Interface de linha de comando do DateGate."""

import argparse
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter_ns
from uuid import uuid4

from pydantic import ValidationError

from dategate.config import BatchConfig, load_config
from dategate.csv_reader import CsvInputError
from dategate.demo import DemoExpectationError, generate_demo
from dategate.exports import ExecutionMetadata, export_report
from dategate.validation import validate_batch


class _CliInputError(ValueError):
    pass


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dategate",
        description="DateGate — validação de arquivos de clientes e pedidos.",
    )
    commands = parser.add_subparsers(dest="command")

    validate = commands.add_parser(
        "validate", help="Valida dois CSVs e grava as saídas."
    )
    validate.add_argument(
        "--customers", type=Path, required=True, help="CSV de clientes."
    )
    validate.add_argument("--orders", type=Path, required=True, help="CSV de pedidos.")
    validate.add_argument(
        "--rules", type=Path, required=True, help="Configuração JSON."
    )
    validate.add_argument(
        "--output", type=Path, required=True, help="Pasta das execuções."
    )

    demo = commands.add_parser("demo", help="Gera os lotes sintéticos da demonstração.")
    demo.add_argument(
        "--output", type=Path, required=True, help="Pasta do manifesto e dos lotes."
    )
    return parser


def _read_config(path: Path) -> BatchConfig:
    try:
        return load_config(path)
    except OSError as error:
        raise _CliInputError(
            f"Não foi possível ler a configuração {path.name!r}."
        ) from error
    except ValidationError as error:
        first = error.errors(
            include_url=False, include_input=False, include_context=False
        )[0]
        field = ".".join(str(part) for part in first["loc"])
        prefix = f" em {field}" if field else ""
        raise _CliInputError(
            f"Configuração inválida{prefix}. {first['msg']}"
        ) from error


def _validate(customers: Path, orders: Path, rules: Path, output: Path) -> int:
    config = _read_config(rules)
    started_at = datetime.now(UTC).isoformat()
    start = perf_counter_ns()
    report = validate_batch(customers, orders, config)
    metadata = ExecutionMetadata(
        started_at=started_at,
        validation_duration_ms=(perf_counter_ns() - start) // 1_000_000,
    )
    target = output / f"run-{uuid4().hex}"
    export_report(report, target, execution=metadata)

    labels = {"customers": "Clientes", "orders": "Pedidos"}
    for source in report.files:
        summary = source.summary
        print(
            f"{labels[source.dataset]} — aceitos {summary.accepted}, "
            f"rejeitados {summary.rejected}, avisos {summary.warnings}."
        )
    print(f"Relatório em {target / 'report.json'}")
    return int(any(source.summary.rejected for source in report.files))


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0

    try:
        if args.output.exists() and not args.output.is_dir():
            raise _CliInputError("A saída deve indicar uma pasta.")
        if args.command == "validate":
            return _validate(args.customers, args.orders, args.rules, args.output)

        manifest = generate_demo(Path.cwd(), args.output)
        print(f"Manifesto em {manifest}")
        return 0
    except (CsvInputError, DemoExpectationError, _CliInputError) as error:
        print(error, file=sys.stderr)
        return 2
    except OSError:
        print("Não foi possível acessar os arquivos da execução.", file=sys.stderr)
        return 3
    except Exception:
        print("Falha interna ao executar o DateGate.", file=sys.stderr)
        return 3
