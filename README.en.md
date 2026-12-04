# DateGate

[Português do Brasil](README.md)

DateGate is a project for validating customer and order CSV files. It is designed to help people who receive those files trace issues to their source and review accepted records before using the data.

The Python package now reads and normalizes a pair of CSV files with explicit configuration (M1). The CLI provides help, the local API provides a health endpoint, and the browser shows the initial screen. Cross-file validation and reporting arrive in M2, and the CLI validation command arrives in M3.

![DateGate initial screen showing that no batches are available](docs/assets/dategate-m0.png)

## Installation

Use `uv` 0.13.12, Python 3.12, and Node.js 24 LTS with npm. The runtime versions are recorded in [.python-version](.python-version) and [.node-version](.node-version). `uv` downloads the configured Python version when needed.

Run both installation commands from the monorepo root to use the lockfiles.

```sh
uv sync --locked --extra api --group dev
npm --prefix web ci
```

In PowerShell, use `npm.cmd` if the execution policy prevents `npm` from running.

## Local development

Use this command to display CLI help.

```sh
uv run --locked dategate --help
```

Start the API and open `http://127.0.0.1:8000/health`. The expected response is `{"status":"ok"}`. Interactive documentation is available at `http://127.0.0.1:8000/docs`.

```sh
uv run --locked --extra api uvicorn dategate.api:app --host 127.0.0.1 --port 8000
```

In a separate terminal, start the interface and open the `Local` address printed by Vite, typically `http://localhost:5173/`. The initial page indicates that no reports are available.

```sh
npm --prefix web run dev
```

## Ingest a batch

The [sample JSON](rules/customers-orders.v1.json) specifies the source headers, delimiter, extra column policy, and null markers for each file. Headers are matched literally. The email mapping is optional. For orders, specify the date format (`%Y-%m-%d`, `%d/%m/%Y`, or `%m/%d/%Y`), decimal separator, scale, and batch currency. Values with more decimal places than the scale produce a conversion issue on the record.

Ingestion accepts UTF-8 with or without a BOM. The configurable defaults per file are 5 MiB, 10,000 data records, and 30 columns. A structural error stops batch ingestion. A value that cannot be converted remains available on the source record alongside the conversion issue.

To try the synthetic batch, run `uv run --locked python` from the repository root and paste the snippet below. The first customer has ID `0007` and spans physical lines 2 and 3. The first order total is available as `Decimal('12.30')`.

```python
from pathlib import Path

from dategate.config import load_config
from dategate.ingestion import ingest_batch

batch = ingest_batch(
    Path("examples/valid/customers.csv"),
    Path("examples/valid/orders.csv"),
    load_config(Path("rules/customers-orders.v1.json")),
)
customer = batch.customers.records[0]
print(customer.values.customer_id, customer.line_start, customer.line_end)
print(customer.transformations)
print(batch.orders.records[0].values.amount)
```

The integration test exercises this batch, a changed header, and rows with invalid dates or amounts.

```sh
uv run --locked pytest tests/python/test_ingestion.py -v
```

## Checks

```sh
uv run --locked --extra api ruff format --check .
uv run --locked --extra api ruff check .
uv run --locked --extra api mypy
uv run --locked --extra api pytest
npm --prefix web run format:check
npm --prefix web run lint
npm --prefix web run typecheck
npm --prefix web run test -- --run
npm --prefix web run build
```

The tests cover configuration, ingestion, normalization, CLI help, API health, and the empty reports screen. The static build is written to `web/dist/`.

## Layout

- `src/dategate/` contains Python ingestion and the CLI and API entry points.
- `tests/python/` contains the Python package tests.
- `rules/` contains the declarative configuration, and `examples/` contains the synthetic CSVs.
- `web/` contains the React application and its checks.
- [plan.md](plan.md) describes the architecture decisions, planned limits, and upcoming milestones.

DateGate is a project by Alexandre Gaia under the [MIT license](LICENSE).
