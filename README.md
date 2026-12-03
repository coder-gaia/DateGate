# DateGate

[English](README.en.md)

O DateGate é um projeto de validação de CSVs de clientes e pedidos. Ele foi planejado para ajudar quem recebe esses arquivos a localizar problemas na origem e conferir os registros aceitos antes de usar os dados.

O scaffold (M0) oferece a ajuda da CLI, um endpoint de saúde na API local e a tela inicial do navegador. A validação dos CSVs e a geração de relatórios entram nos próximos milestones. A demonstração estática prevista usará lotes sintéticos processados pelo motor Python.

![Tela inicial do DateGate com a mensagem “Nenhum lote disponível”](docs/assets/dategate-m0.png)

## Instalação

Use `uv` 0.13.12, Python 3.12 e Node.js 24 LTS com npm. As versões dos ambientes estão em [.python-version](.python-version) e [.node-version](.node-version). O `uv` baixa a versão de Python configurada quando necessário.

Execute os dois comandos de instalação na raiz do monorepo para usar os lockfiles.

```sh
uv sync --locked --extra api --group dev
npm --prefix web ci
```

Em PowerShell, use `npm.cmd` se a política de execução impedir a execução de `npm`.

## Execução local

A ajuda da CLI está disponível com este comando.

```sh
uv run --locked dategate --help
```

Inicie a API e abra `http://127.0.0.1:8000/health`. A resposta esperada é `{"status":"ok"}`. A documentação interativa fica em `http://127.0.0.1:8000/docs`.

```sh
uv run --locked --extra api uvicorn dategate.api:app --host 127.0.0.1 --port 8000
```

Em outro terminal, inicie a interface e abra o endereço `Local` mostrado pelo Vite, normalmente `http://localhost:5173/`. A página inicial indica que não há relatórios disponíveis.

```sh
npm --prefix web run dev
```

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
npm --prefix web run build
```

Os testes deste marco verificam a ajuda da CLI, a saúde da API e a tela sem relatórios. O build estático fica em `web/dist/`.

## Organização

- `src/dategate/` reúne o pacote Python e os pontos de entrada da CLI e da API.
- `tests/python/` contém os testes do pacote Python.
- `web/` contém a aplicação React e suas verificações.
- [plan.md](plan.md) descreve as decisões de arquitetura, os limites previstos e os próximos milestones.

O DateGate é um projeto de Alexandre Gaia sob a [licença MIT](LICENSE).
