"""Interface de linha de comando do DateGate."""

import argparse
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dategate",
        description="DateGate — validação de arquivos de clientes e pedidos em desenvolvimento.",
    )
    parser.parse_args(argv)
    parser.print_help()
    return 0
