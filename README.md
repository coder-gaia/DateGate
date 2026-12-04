# DateGate

[English](README.en.md)

O DateGate valida CSVs de clientes e pedidos. Ele ajuda equipes de operações e integração a localizar problemas na origem e conferir os registros aceitos antes de importar um lote.

O motor Python lê, normaliza e valida os dois CSVs. A CLI gera relatórios e exporta registros aceitos, rejeitados e seus problemas. A API FastAPI recebe lotes locais em `POST /validate` e retorna o mesmo relatório. A interface explora e compara os relatórios dos lotes sintéticos.

![Resumo do lote sintético no DateGate, com contagens por arquivo e downloads](docs/assets/dategate-m4.png)

## Instalação

Use `uv` 0.13.12, Python 3.12 e Node.js 24 LTS com npm. As versões dos ambientes estão em [.python-version](.python-version) e [.node-version](.node-version). O `uv` baixa a versão de Python configurada quando necessário.

Se o Windows disser que `uv` não é reconhecido, instale-o com `winget install --id astral-sh.uv -e`. Abra um novo terminal e confirme com `uv --version`. [Instalação oficial do uv](https://docs.astral.sh/uv/getting-started/installation/#winget)

Execute os dois comandos de instalação na raiz do monorepo para usar os lockfiles.

```sh
uv sync --locked --extra api --group dev
npm --prefix web ci
```

Em PowerShell, use `npm.cmd` se a política de execução impedir a execução de `npm`.

## Execução local

### Terminal 1 — API Python na raiz

Na pasta `DateGate`, onde fica o `pyproject.toml`, rode o Uvicorn. Deixe o terminal aberto e acesse `http://127.0.0.1:8000/health`. A resposta esperada é `{"status":"ok"}`. A documentação interativa fica em `http://127.0.0.1:8000/docs`.

```sh
uv run --locked --extra api uvicorn dategate.api:app --host 127.0.0.1 --port 8000
```

### Terminal 2 — React em `web/`

Em outro terminal aberto na raiz do DateGate, gere os relatórios, entre em `web` e inicie o Vite. Abra o endereço `Local` que ele mostrar, normalmente `http://localhost:5173/`. A demonstração funciona com a API parada.

```sh
uv run --locked dategate demo --output web/public/reports
cd web
npm run dev
```

## Validar um lote pela API local

Com o Uvicorn rodando no primeiro terminal, abra `http://127.0.0.1:8000/docs`. Em `POST /validate`, selecione os dois CSVs nos campos `customers` e `orders` e cole o JSON da configuração no campo `rules`. O comando abaixo envia o mesmo lote pelo CMD a partir da raiz do DateGate.

```bat
curl.exe --fail-with-body -F "customers=@examples/valid/customers.csv" -F "orders=@examples/valid/orders.csv" -F "rules=<rules/customers-orders.v1.json" http://127.0.0.1:8000/validate
```

O lote válido retorna HTTP `200` e 2 clientes e 2 pedidos aceitos. Use `examples/inconsistent/` nos dois caminhos para obter um relatório `200` com 4 clientes e 7 pedidos rejeitados. Para comparar o JSON com a CLI, use os mesmos conteúdos, nomes de arquivos e configuração.

A API retorna `400` para multipart malformado, `413` para excesso de bytes e `422` para configuração ou estrutura de CSV inválida. Os limites por arquivo são 5 MiB, 10.000 registros e 30 colunas. O campo `rules` aceita até 64 KiB de JSON UTF-8, e o corpo completo aceita até 10 MiB + 128 KiB. A configuração pode reduzir os limites por arquivo.

## Validar um lote pela CLI

Em um terminal na raiz do DateGate, rode a CLI com o lote sintético. Ela executa a validação e imprime o caminho do `report.json`.

```sh
uv run --locked dategate validate --customers examples/valid/customers.csv --orders examples/valid/orders.csv --rules rules/customers-orders.v1.json --output artifacts/valid
```

Cada chamada gera uma pasta `run-*` dentro do destino. Ela reúne o relatório, os CSVs `customers.accepted.csv`, `orders.accepted.csv`, `customers.rejected.csv`, `orders.rejected.csv` e `issues.csv`, além dos metadados de execução em `execution.json`. Os CSVs de aceitos usam os valores normalizados. Os de rejeitados incluem as linhas de origem. Os CSVs de exportação prefixam com apóstrofo células que podem ser interpretadas como fórmulas. O JSON preserva os valores originais.

Para testar os erros conhecidos, troque os dois caminhos `examples/valid/` por `examples/inconsistent/`. O lote contém 4 clientes e 7 pedidos rejeitados. No Prompt de Comando, rode `echo %ERRORLEVEL%` imediatamente depois da validação para ver o código de saída.

| Código | Resultado |
| --- | --- |
| `0` | Execução concluída sem registros rejeitados, com ou sem avisos. |
| `1` | Execução concluída com registros rejeitados e relatório disponível. |
| `2` | Problema na entrada, na configuração ou no uso do comando. |
| `3` | Falha técnica durante a execução. |

## Gerar os lotes da demonstração

Na raiz, rode o comando abaixo para gerar o `manifest.json` e os relatórios dos dois lotes sintéticos. O gerador confere as contagens e os problemas esperados antes de publicar o manifesto local.

```sh
uv run --locked dategate demo --output web/public/reports
```

### Explorar a demonstração

1. Abra o **Lote com inconsistências**. O resumo mostra 15 registros recebidos e 11 rejeitados. Selecione o indicador de rejeitados para abrir os registros filtrados.
2. Na aba **Problemas**, busque `31/02/2026` e abra **Ver detalhe**. Confira o valor original e a linha do pedido. Feche com `Esc` para voltar ao controle da tabela.
3. Em **Comparar lotes**, selecione **Lote válido**. Confira a diferença de rejeitados e os hashes dos arquivos de cada lote.
4. Alterne o lote exibido e use **Baixar relatório** para baixar o JSON do lote atual. Os CSVs ficam nas exportações do resumo.

### Reproduzir o build estático

Depois de gerar os relatórios, execute os comandos abaixo na raiz. O build verifica o manifesto, o JSON Schema e os downloads antes de montar `web/dist/`.

```sh
npm --prefix web run build
npm --prefix web run preview
```

O GitHub Actions guarda a pasta estática como artefato `dategate-static` nas execuções bem-sucedidas de `main`. O artefato usa dados sintéticos. Arquivos próprios são processados com a CLI ou a API no computador. [Execuções do CI](https://github.com/coder-gaia/DateGate/actions/workflows/ci.yml) · [Guia de publicação](docs/publishing.md)

## Ingestão de um lote

O [JSON de exemplo](rules/customers-orders.v1.json) define os cabeçalhos de origem, o delimitador, o tratamento de colunas extras e os marcadores de nulo para cada arquivo. Os cabeçalhos são comparados literalmente. O email pode ficar sem mapeamento. Para pedidos, declare o formato de data (`%Y-%m-%d`, `%d/%m/%Y` ou `%m/%d/%Y`), o separador decimal, a escala e a moeda do lote. Valores com mais casas que a escala geram um problema de conversão no registro.

A ingestão aceita UTF-8 com ou sem BOM. Cada arquivo tem limites configuráveis de 5 MiB, 10.000 registros de dados e 30 colunas por padrão. Uma falha estrutural interrompe a leitura do lote. Um valor que não pode ser convertido continua disponível no registro de origem, junto ao problema de conversão.

Para experimentar o lote sintético, execute `uv run --locked python` na raiz e cole o trecho abaixo. O primeiro cliente tem ID `0007` e ocupa as linhas físicas 2 e 3. O total do primeiro pedido fica disponível como `Decimal('12.30')`.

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

O teste de integração exercita esse lote, um cabeçalho alterado e linhas com datas ou valores inválidos.

```sh
uv run --locked pytest tests/python/test_ingestion.py -v
```

## Validar um lote com Python

Em um terminal na raiz, execute `uv run --locked python` e cole o trecho abaixo. O lote sintético consistente está em `examples/valid/`. No lote `examples/inconsistent/`, são aceitos 2 de 6 clientes e 2 de 9 pedidos.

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

O email é opcional. Quando informado, deve usar o formato ASCII `nome@dominio.ext`. A remoção de espaços externos de um identificador gera um aviso que preserva a aceitação quando o registro passa nas demais regras.

O [JSON Schema](shared/schemas/report.v1.schema.json) descreve o formato do relatório. Para regenerá-lo a partir do contrato Python, rode `uv run --locked python -m dategate.report` na raiz.

## Verificações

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

Para executar os testes de navegador, gere os relatórios e construa a interface antes de rodar Playwright. O build estático fica em `web/dist/`.

```sh
uv run --locked dategate demo --output web/public/reports
npm --prefix web run build
npm --prefix web exec -- playwright install --only-shell chromium
npm --prefix web run test:e2e
```

Os testes cobrem configuração, ingestão, validação, contrato de relatório, CLI, exportações, equivalência da API e da CLI, limites de upload e exploração dos relatórios em desktop e celular.

## Organização

- `src/dategate/` reúne o motor Python e os pontos de entrada da CLI e da API.
- `tests/python/` contém os testes do pacote Python.
- `rules/` contém a configuração declarativa, e `examples/` contém os CSVs sintéticos.
- `shared/` contém o esquema do relatório e um exemplo de saída do motor.
- `web/` contém a aplicação React e suas verificações.
- [docs/architecture.md](docs/architecture.md) detalha o fluxo e os limites de cada componente.
- [plan.md](plan.md) descreve as decisões de arquitetura, os limites previstos e os próximos milestones.

O DateGate é um projeto de Alexandre Gaia sob a [licença MIT](LICENSE).
