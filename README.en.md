# DateGate

[Português do Brasil](README.md)

DateGate validates customer and order CSV files. It helps operations and integration teams trace issues to their source and review accepted records before importing a batch.

The Python engine reads, normalizes and validates both CSV files. The CLI generates reports and exports accepted records, rejected records and their issues. The FastAPI server accepts local batches at `POST /validate` and returns the same report. The browser explores and compares reports from the synthetic batches.

![DateGate synthetic batch overview with per-file counts and downloads](docs/assets/dategate-m4.png)

## Installation

Use `uv` 0.13.12, Python 3.12, and Node.js 24 LTS with npm. The runtime versions are recorded in [.python-version](.python-version) and [.node-version](.node-version). `uv` downloads the configured Python version when needed.

If Windows says `uv` is not recognized, install it with `winget install --id astral-sh.uv -e`. Open a new terminal and confirm with `uv --version`. [Official uv installation guide](https://docs.astral.sh/uv/getting-started/installation/#winget)

Run both installation commands from the monorepo root to use the lockfiles.

```sh
uv sync --locked --extra api --group dev
npm --prefix web ci
```

In PowerShell, use `npm.cmd` if the execution policy prevents `npm` from running.

## Local development

### Terminal 1 — Python API at the repository root

Run Uvicorn from the `DateGate` folder, where `pyproject.toml` lives. Keep that terminal open and visit `http://127.0.0.1:8000/health`. The expected response is `{"status":"ok"}`. Interactive documentation is available at `http://127.0.0.1:8000/docs`.

```sh
uv run --locked --extra api uvicorn dategate.api:app --host 127.0.0.1 --port 8000
```

### Terminal 2 — React in `web/`

Open another terminal at the DateGate root, generate the reports, enter `web` and start Vite. Open the `Local` address it prints, typically `http://localhost:5173/`. The demo works with the API stopped.

```sh
uv run --locked dategate demo --output web/public/reports
cd web
npm run dev
```

## Validate a batch through the local API

With Uvicorn running in the first terminal, open `http://127.0.0.1:8000/docs`. In `POST /validate`, choose both CSVs in `customers` and `orders`, and paste the configuration JSON into `rules`. The following command sends the same batch from the DateGate root in Windows Command Prompt.

```bat
curl.exe --fail-with-body -F "customers=@examples/valid/customers.csv" -F "orders=@examples/valid/orders.csv" -F "rules=<rules/customers-orders.v1.json" http://127.0.0.1:8000/validate
```

The valid batch returns HTTP `200` with 2 accepted customers and 2 accepted orders. Use `examples/inconsistent/` in both paths to get a `200` report with 4 rejected customers and 7 rejected orders. To compare the JSON with the CLI, use the same contents, filenames, and configuration.

The API returns `400` for malformed multipart requests, `413` for byte limits, and `422` for invalid configuration or CSV structure. Per-file limits are 5 MiB, 10,000 records, and 30 columns. The `rules` field accepts up to 64 KiB of UTF-8 JSON, and the whole request body can be up to 10 MiB + 128 KiB. Configuration can lower the per-file limits.

## Validate a batch from the command line

From the DateGate root, run the CLI with the synthetic batch. It validates the inputs and prints the path to `report.json`.

```sh
uv run --locked dategate validate --customers examples/valid/customers.csv --orders examples/valid/orders.csv --rules rules/customers-orders.v1.json --output artifacts/valid
```

Each call creates a `run-*` folder inside the destination. It contains the report, `customers.accepted.csv`, `orders.accepted.csv`, `customers.rejected.csv`, `orders.rejected.csv`, `issues.csv`, and the execution metadata in `execution.json`. Accepted CSVs use normalized values. Rejected CSVs include the source lines. CSV exports prefix cells that may be interpreted as formulas with an apostrophe. The JSON preserves the original values.

To test the known issues, change both `examples/valid/` paths to `examples/inconsistent/`. This batch has 4 rejected customers and 7 rejected orders. In Windows Command Prompt, run `echo %ERRORLEVEL%` immediately after validation to see the exit code.

| Code | Result |
| --- | --- |
| `0` | Completed without rejected records, with or without warnings. |
| `1` | Completed with rejected records and a report available. |
| `2` | Input, configuration, or command usage problem. |
| `3` | Technical failure during execution. |

## Generate the demo batches

From the repository root, run the command below to generate `manifest.json` and the reports for the two synthetic batches. The generator verifies expected counts and issues before publishing the local manifest.

```sh
uv run --locked dategate demo --output web/public/reports
```

### Explore the demo

1. Open **Lote com inconsistências**. The overview shows 15 records and 11 rejections. Select the rejection count to open the filtered records view.
2. In **Problemas**, search for `31/02/2026` and open **Ver detalhe**. Check the original value and the order's source line. Press `Esc` to return to the table control.
3. In **Comparar lotes**, select **Lote válido**. Check the difference in rejected records and the file hashes for both batches.
4. Change the displayed batch and use **Baixar relatório** to download its JSON. The overview's exports include the CSVs.

### Reproduce the static build

After generating the reports, run these commands from the repository root. The build verifies the manifest, JSON Schema, and downloads before assembling `web/dist/`.

```sh
npm --prefix web run build
npm --prefix web run preview
```

GitHub Actions stores the static folder as the `dategate-static` artifact on successful `main` runs. The artifact uses synthetic data. Process your own files locally through the CLI or API. [CI runs](https://github.com/coder-gaia/DateGate/actions/workflows/ci.yml) · [Publishing guide in Portuguese](docs/publishing.md)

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

## Validate a batch with Python

From the repository root, run `uv run --locked python` and paste the snippet below. The consistent synthetic batch is in `examples/valid/`. The `examples/inconsistent/` batch has 2 accepted customers out of 6 and 2 accepted orders out of 9.

```python
from pathlib import Path

from dategate.config import load_config
from dategate.validation import validate_batch

folder = Path("examples/inconsistent")
report = validate_batch(
    folder / "customers.csv",
    folder / "orders.csv",
    load_config(Path("rules/customers-orders.v1.json")),
)
print([source.summary for source in report.files])
print([issue.code for issue in report.issues])
```

Email is optional. When provided, it must follow the ASCII format `name@domain.tld`. Trimming outer whitespace from an identifier creates a warning. The record remains accepted if it passes the other rules.

The [JSON Schema](shared/schemas/report.v1.schema.json) describes the report format. To regenerate it from the Python contract, run `uv run --locked python -m dategate.report` from the repository root.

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
```

For browser tests, generate the reports and build the frontend before running Playwright. The static build is written to `web/dist/`.

```sh
uv run --locked dategate demo --output web/public/reports
npm --prefix web run build
npm --prefix web exec -- playwright install --only-shell chromium
npm --prefix web run test:e2e
```

The tests cover configuration, ingestion, validation, the report contract, the CLI, exports, API and CLI equivalence, upload limits, and report exploration on desktop and mobile.

## Layout

- `src/dategate/` contains the Python engine and the CLI and API entry points.
- `tests/python/` contains the Python package tests.
- `rules/` contains the declarative configuration, and `examples/` contains the synthetic CSVs.
- `shared/` contains the report schema and a sample engine output.
- `web/` contains the React application and its checks.
- [docs/architecture.md](docs/architecture.md) details the flow and limits of each component in Portuguese.
- [plan.md](plan.md) describes the architecture decisions, planned limits, and upcoming milestones.

DateGate is a project by Alexandre Gaia under the [MIT license](LICENSE).
