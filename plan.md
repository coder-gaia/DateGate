# DateGate — plano de implementação

> Repositório de destino: [coder-gaia/DateGate](https://github.com/coder-gaia/DateGate)
>
> - Autor do projeto: Alexandre Gaia
> - Idioma principal: português do Brasil
> - Estado: M0 a M6 concluídos
> - Data do plano: 3 de dezembro de 2026

## 1. Objetivo e limite desta entrega

Construir o **DateGate**, uma ferramenta de validação de dados que recebe arquivos de clientes e pedidos, identifica inconsistências, registra a origem de cada problema e produz relatórios navegáveis e arquivos de saída.

O projeto deve demonstrar Python aplicado a um problema de negócio, SQL, validação explícita, testes automatizados, uma interface React bem cuidada e um fluxo de publicação reproduzível.

O primeiro ciclo entregou o scaffold do monorepo (M0). Os ciclos de implementação seguem o checklist de progresso. A publicação da demonstração é uma etapa posterior, mediante solicitação.

O nome adotado em código, documentação e interface será **DateGate**, conforme o repositório informado. Usar `dategate` para o pacote e a CLI. Não renomear automaticamente para DataGate.

### Resultado esperado do MVP

Uma pessoa consegue abrir a demonstração, escolher um lote, entender por que determinados registros foram rejeitados, localizar os valores de origem e baixar o relatório ou os registros aceitos.

Com o projeto instalado localmente, consegue executar o mesmo motor sobre seus próprios arquivos pela CLI e pela API FastAPI.

## 2. Requisitos que orientam todas as decisões

| Requisito | Decisão |
| --- | --- |
| Custo adicional zero | Usar desenvolvimento local, recursos gratuitos de CI e publicação estática, dentro das cotas. |
| Sem cold start na demonstração | A navegação pública não depende de um processo Python iniciado sob demanda. |
| Preservar os créditos do Bora | Não usar a VM, o banco, os créditos ou a assinatura Azure do Bora. |
| Python com responsabilidade real | O motor Python processa os arquivos e gera os resultados exibidos. |
| Interface utilizável | Filtros, ordenação, navegação e downloads funcionam no navegador. |
| Testes automatizados | Cobrir regras, contratos, arquivos inválidos, CLI, API e jornadas principais da interface. |
| Documentação bilíngue | `README.md` em pt-BR e `README.en.md` em inglês, com conteúdo equivalente. |
| Licença | MIT, com copyright de Alexandre Gaia. |
| Commits | Conventional Commits, título em inglês e corpo conciso em pt-BR. |
| Cadência | Um commit por milestone; após o scaffold inicial, trabalhar em ciclos de dois milestones e entregar orientações de teste no chat. |
| Atribuição | Sob hipótese alguma atribuir coautoria ou colaboração à IA. |

### Limite da promessa de hospedagem

A demonstração publicada apresenta relatórios produzidos antecipadamente. Ela **não é uma API FastAPI hospedada** e não aceita CSVs do visitante para processamento remoto.

A API existe para execução local e testes de integração. Hospedar Python permanentemente ficará fora do MVP, salvo nova decisão explícita sobre infraestrutura.

Servir arquivos estáticos elimina a espera por um backend de validação acordar. Isso não significa latência de rede zero, carregamento instantâneo em qualquer dispositivo ou garantia de disponibilidade permanente do provedor.

## 3. Escopo do produto

### Incluído

- Dois tipos de entrada: clientes e pedidos, em CSV.
- Configuração explícita de mapeamento de colunas e formatos.
- Validação estrutural dos arquivos.
- Validação de campos, duplicatas e referências entre arquivos.
- Normalização rastreável, sem correções silenciosas.
- Relatório JSON versionado.
- Exportação dos registros aceitos, rejeitados e dos problemas encontrados.
- CLI para processamento local.
- API FastAPI local para lotes pequenos.
- Demonstração React com lotes sintéticos processados pelo motor.
- CI, documentação, licença e roteiro de teste manual.

### Fora do MVP

- Contas, login, cobrança, equipes e múltiplos tenants.
- Banco de produção, filas e workers permanentes.
- Upload público de CSV para um servidor.
- Editor visual de regras arbitrárias.
- Execução de SQL, Python ou expressões enviados pelo usuário.
- Excel, PDF, OCR e conectores para sistemas externos.
- Reparação automática de dados por modelos generativos.
- Processamento ilimitado de arquivos ou promessa de escala sem medição.
- Reescrita do motor em JavaScript para simular Python no site.

### Jornadas principais

1. **Explorar um lote:** abrir o resumo, filtrar uma categoria de problema e consultar a linha de origem.
2. **Entender uma rejeição:** ver regra, campo, valor recebido e motivo.
3. **Conferir uma normalização:** comparar valor original e valor normalizado.
4. **Exportar:** baixar os registros aceitos e o relatório completo.
5. **Validar um arquivo próprio localmente:** executar a CLI ou enviar os dois arquivos à API local.
6. **Comparar execuções:** comparar resultados de dois relatórios gerados previamente, indicando arquivos e versões de regras utilizados.

## 4. Arquitetura

### Componentes

| Componente | Responsabilidade | Ambiente |
| --- | --- | --- |
| Motor Python | Ler, normalizar, validar e produzir resultados. | Local e CI. |
| DuckDB | Consultas sobre tabelas de entrada para duplicatas, referências e agregações. | Em memória, por execução. |
| CLI | Coordenar uma execução e gravar artefatos. | Local e CI. |
| FastAPI | Expor o mesmo motor por HTTP, com limites de entrada. | Local e testes. |
| React | Apresentar relatórios e executar interações de leitura. | Navegador. |
| GitHub Actions | Verificar o código, gerar os exemplos e construir a interface. | Jobs finitos. |
| Hospedagem estática | Entregar o build e seus relatórios. | Cloudflare Pages Free ou equivalente gratuito validado. |

O motor não deve importar FastAPI, React ou componentes de publicação. CLI e API chamam a mesma função de aplicação.

A interface usa o relatório como contrato. Não consulta DuckDB diretamente nem recalcula as regras de negócio.

### Stack inicial

- Python 3.12, com versão de desenvolvimento registrada no repositório.
- `uv` para ambiente, dependências e `uv.lock`.
- Pydantic para configuração e contratos tipados.
- DuckDB para operações tabulares.
- Biblioteca padrão para a CLI, evitando dependência sem necessidade.
- FastAPI e Uvicorn como dependências opcionais da interface HTTP.
- pytest, Ruff e verificação estática de tipos no Python.
- Node.js 24 LTS, React, TypeScript e Vite.
- npm, com `web/package-lock.json`.
- CSS com tokens próprios e componentes pequenos.
- Vitest, Testing Library e Playwright.
- JSON Schema compartilhado para verificar os relatórios consumidos pelo frontend.

As versões exatas das dependências serão verificadas e fixadas durante M0. Não usar intervalos ou instalações implícitas que impeçam reproduzir o ambiente.

### Estrutura prevista

| Caminho | Conteúdo |
| --- | --- |
| `plan.md` | Este plano e o estado dos milestones. |
| `AGENTS.md` | Regras de trabalho, commits, verificações e cadência. |
| `README.md`, `README.en.md` | Apresentação, execução e limites em ambos os idiomas. |
| `LICENSE` | Texto integral da licença MIT. |
| `pyproject.toml`, `uv.lock` | Pacote Python e dependências. |
| `src/dategate/` | Ingestão, modelos, normalização, validações, relatório, CLI e API. |
| `tests/python/` | Testes unitários, de integração e de contrato. |
| `web/` | Aplicação React, testes e configuração de build. |
| `shared/schemas/` | JSON Schema versionado do relatório. |
| `shared/fixtures/` | Relatórios mínimos usados nos testes de contrato. |
| `examples/` | CSVs sintéticos pequenos, suas configurações e resultados esperados. |
| `rules/` | Configurações declarativas versionadas. |
| `docs/` | Arquitetura, decisões, design, validação e publicação. |
| `.github/workflows/` | CI e preparação dos artefatos estáticos. |
| `artifacts/` | Saídas locais ignoradas pelo Git. |
| `web/public/reports/` | Relatórios gerados para o build, sem edição manual. |

Separar o esquema canônico dos fixtures de teste e dos relatórios gerados. Alterações no contrato devem ser verificadas contra a interface.

## 5. Entradas, regras e comportamento

### Esquema inicial

| Arquivo | Campo | Regra básica |
| --- | --- | --- |
| Clientes | `customer_id` | Texto obrigatório e único; preservar zeros à esquerda. |
| Clientes | `name` | Texto obrigatório após normalização permitida. |
| Clientes | `email` | Opcional; quando preenchido, validar o formato declarado. |
| Pedidos | `order_id` | Texto obrigatório e único; preservar zeros à esquerda. |
| Pedidos | `customer_id` | Referência obrigatória a um cliente válido. |
| Pedidos | `ordered_at` | Data válida no formato configurado para a origem. |
| Pedidos | `amount` | Valor decimal não negativo, com precisão configurada. |

Todos os valores são lidos inicialmente como texto. A inferência automática do CSV ou do banco não pode converter identificadores, remover zeros ou reinterpretar datas.

Usar decimal exato para valores monetários, sem depender de ponto flutuante binário. Os exemplos iniciais usam uma única moeda, explicitamente declarada.

### Regras de interpretação

- Aceitar UTF-8, incluindo BOM quando presente.
- Exigir delimitador e formato de datas conhecidos na configuração.
- Rejeitar cabeçalhos duplicados, ausência de colunas obrigatórias e linhas estruturalmente malformadas.
- Definir o tratamento de colunas extras na configuração; não descartá-las silenciosamente.
- Não adivinhar se uma data ambígua usa dia/mês ou mês/dia.
- Não converter qualquer marcador textual em nulo por conveniência. Os marcadores aceitos devem ser explícitos.
- Registrar transformações como remoção de espaços externos e padronização de datas.
- Preservar o arquivo original e os valores de origem para inspeção.

### Duplicatas e referências

- Todas as ocorrências de uma chave duplicada recebem erro; nenhuma delas é escolhida arbitrariamente como correta.
- Chaves vazias recebem erro de campo obrigatório e não entram no conjunto de identificadores válidos.
- Um pedido somente pode referenciar um cliente cuja linha esteja válida e cuja chave seja única.
- Distinguir cliente inexistente, cliente duplicado e cliente presente com linha inválida.
- Erros derivados de problemas na tabela de clientes devem apontar essa dependência para evitar mensagens confusas.
- Um registro pode ter vários problemas, mas entra uma única vez nas contagens de registros rejeitados.

### Normalização e rejeição

Normalização não é sinônimo de correção. Uma transformação permitida precisa ter regra, valor anterior e valor posterior registrados.

Uma linha é rejeitada quando contém ao menos um problema de severidade de erro. Avisos não impedem a aceitação, mas permanecem no relatório.

Nenhuma linha rejeitada pode aparecer no arquivo de registros aceitos.

### Classes de resultado

| Situação | Comportamento |
| --- | --- |
| Dados válidos | Relatório normal, sem erros de validação. |
| Dados com linhas inválidas | Relatório normal, com aceitos, rejeitados e problemas. |
| Arquivo ilegível ou com estrutura inválida | Erro de entrada com arquivo e motivo; não produzir um relatório aparentemente completo. |
| Configuração inválida | Recusar a execução antes do processamento. |
| Falha interna | Informar erro técnico sem expor detalhes sensíveis; não classificar como problema dos dados. |

### Limites iniciais

Adotar limites configuráveis e documentados para o caminho síncrono:

- Dois arquivos por lote, um de cada tipo.
- Até 5 MiB por arquivo.
- Até 10.000 registros de dados por arquivo.
- Até 30 colunas por arquivo.

Esses valores são limites propostos de escopo, não resultados de benchmark. Devem ser confirmados no desenvolvimento e testados na fronteira.

Controlar bytes durante a leitura, antes de carregar integralmente uma entrada excessiva. A API deve retornar erro explícito ao ultrapassar limites.

## 6. Contrato de relatório e reprodutibilidade

### Conteúdo do relatório

- `schema_version`: versão do formato do relatório.
- `engine_version`: versão do motor.
- `rules_version` e identificação da configuração utilizada.
- `report_id`: identificador derivado dos insumos e das versões.
- Arquivos de origem com nome lógico e hash.
- Resumo por arquivo: total, aceitos, rejeitados e quantidade de avisos.
- Problemas com código estável, severidade, arquivo, registro, campo e mensagem.
- Valores originais e transformações aplicadas.
- Referências necessárias para localizar problemas entre tabelas.

Definir separadamente **índice do registro de dados** e **linha física do CSV**. Campos entre aspas podem conter quebras de linha; a interface não deve apresentar números de linha inexatos.

### Propriedades obrigatórias

- Mesmos arquivos, configuração e versões produzem o mesmo conteúdo semântico.
- Ordenação estável de arquivos, registros, regras e problemas.
- Serialização canônica para hashes e verificações de igualdade.
- Horário de execução e duração ficam em metadados de execução separados.
- Não usar UUID aleatório ou relógio de parede para identificar o resultado determinístico.
- Contagens devem fechar: aceitos mais rejeitados equivalem aos registros de dados processados em cada arquivo.
- A ordem dos problemas não deve variar conforme o plano de execução do DuckDB.
- Uma mudança de versão do esquema exige atualização explícita dos consumidores e dos fixtures.

O JSON Schema deve ser exportado a partir do contrato canônico e usado para verificar os relatórios no frontend. Evitar manter manualmente dois contratos independentes.

### Saídas

- Relatório JSON canônico.
- CSVs de registros aceitos.
- CSVs de rejeitados e problemas associados.
- Metadados de execução separados.
- Manifesto com os relatórios disponíveis na demonstração.

Escrever artefatos de forma atômica e sem alterar as entradas. Exportações destinadas a planilhas devem tratar células textuais que possam ser interpretadas como fórmulas, preservando os valores originais no relatório.

## 7. Direção visual

### Conceito

Uma ferramenta de dados limpa e extremamente elegante, com referência aos softwares e sites profissionais do começo dos anos 2000: superfícies claras, abas compactas, linhas finas, acabamento discretamente metálico e hierarquia visual precisa.

As cores chamativas aparecem em pontos estratégicos: ação principal, seleção ativa, indicadores e sinalização de problemas. O restante da interface oferece espaço e legibilidade.

### Paleta inicial

| Token | Cor proposta | Uso |
| --- | --- | --- |
| Fundo | `#F3F0E8` | Área principal, levemente quente. |
| Superfície | `#FFFDFA` | Painéis e tabelas. |
| Texto | `#17202A` | Conteúdo e títulos. |
| Texto secundário | `#52605F` | Legendas e metadados. |
| Borda | `#D6D4CB` | Divisórias e contornos discretos. |
| Azul | `#2457F5` | Ação principal, seleção e foco. |
| Lima | `#DDF16D` | Destaques pontuais, com texto escuro. |
| Âmbar | `#F2B747` | Avisos, acompanhados de texto e ícone. |
| Vermelho | `#B93737` | Erros e rejeições. |

A paleta é uma direção inicial. Verificar contraste nas combinações efetivamente utilizadas antes de consolidar os tokens.

### Componentes e composição

- Cabeçalho discreto com nome do produto e seletor de lote.
- Navegação compacta, com abas para resumo, problemas e registros.
- Painéis de resumo com números provenientes do relatório carregado.
- Tabela como elemento central, com ordenação, filtros e paginação.
- Painel de detalhe para a linha selecionada.
- Comparação entre original e normalizado.
- Downloads próximos do contexto a que pertencem.
- Tratamento completo dos estados vazio, carregando, erro e relatório incompatível.
- Fontes locais do sistema, com referência a Tahoma/Segoe UI/Arial; monoespaçada para IDs e dados técnicos.
- Gradientes muito suaves e sombras curtas apenas quando ajudarem a distinguir controles.
- Microinterações curtas e respeito à preferência por redução de movimento.

### Acessibilidade e conteúdo

- Navegação por teclado e foco visível.
- Tabelas semânticas e controles com nomes acessíveis.
- Cor nunca é o único meio de distinguir erro, aviso ou sucesso.
- Contraste de texto e controles verificado.
- Foco restaurado ao fechar o painel de detalhe.
- Layout utilizável em desktop e celular.
- Rolagem horizontal limitada à tabela quando necessária.
- Interface pública em pt-BR; documentação também em inglês.
- Identificar os lotes como dados de demonstração.
- Informar claramente que a validação de CSVs próprios acontece localmente.
- Não inserir métricas inventadas, selos de qualidade sem evidência ou indicadores decorativos.

## 8. Estratégia de testes

Testar comportamento observável e regras de negócio. Não perseguir uma quantidade arbitrária de testes nem usar snapshots extensos como substituto de verificações relevantes.

| Camada | Verificações essenciais |
| --- | --- |
| Ingestão | BOM, UTF-8 inválido, delimitador, cabeçalhos, campos entre aspas, quebras de linha e limites. |
| Normalização | Zeros à esquerda, espaços, datas ambíguas, decimais, marcadores de nulo e rastreabilidade. |
| Regras | Campos obrigatórios, tipos, duplicatas, referências e avisos. |
| Integração DuckDB | Consultas reais sobre fixtures pequenos, inclusive duplicatas e referências a clientes inválidos. |
| Invariantes | Contagens consistentes, nenhuma rejeição em aceitos e estabilidade do resultado. |
| Contrato | Relatório validado pelo esquema e aceito pelo frontend; versão incompatível tratada explicitamente. |
| CLI | Arquivos gerados, mensagens, códigos de saída e caminhos com espaços. |
| API | Upload válido, erro estrutural, excesso de tamanho, ausência de arquivo e equivalência com a CLI. |
| Componentes | Filtros, ordenação, seleção, estado vazio e detalhes de um problema. |
| E2E | Explorar lote, localizar erro conhecido, abrir detalhe, baixar arquivo e navegar por teclado. |
| Build estático | Carregar a aplicação sem backend, recarregar uma rota e não depender de endpoints locais. |

### Fixtures obrigatórios

- Um lote totalmente válido.
- Um lote com erros em campos e normalizações permitidas.
- Um lote com chaves duplicadas.
- Um pedido com cliente inexistente.
- Um pedido com cliente existente, mas inválido.
- Um arquivo com mudança de cabeçalho.
- Um arquivo com campo multilinha.
- Entradas imediatamente abaixo e acima dos limites.
- Conteúdo textual potencialmente interpretável como fórmula de planilha.

### Critérios de execução

- Testes do motor e de contrato a cada mudança relevante.
- Testes da interface quando o comportamento da interface mudar.
- E2E sobre o build com relatórios gerados pelo motor real.
- Nenhuma dependência de serviços pagos ou dados pessoais.
- Não ocultar falhas com repetição indiscriminada, `skip`, `xfail` ou `continue-on-error`.
- Medidas de desempenho, quando realizadas, devem registrar ambiente, volume e metodologia; não virar promessa genérica de capacidade.

## 9. Milestones e critérios de aceite

Cada milestone corresponde a um commit. O estado de cada entrega consta no checklist de progresso.

### M0 — Scaffold e fundação

**Objetivo:** preparar um projeto executável e verificável, sem antecipar o motor completo.

**Entregáveis:**

- Estrutura Python e React.
- Configuração de ambientes, lockfiles, formatação e lint.
- CLI com ajuda inicial.
- API local com endpoint de saúde.
- Interface inicial com os tokens visuais e estado vazio honesto.
- CI inicial para as verificações já existentes.
- `AGENTS.md`, READMEs bilíngues, licença MIT e este plano.
- Configuração para ignorar ambientes, caches, segredos e saídas geradas.

**Aceite:**

- Um checkout limpo instala as dependências com os lockfiles.
- O frontend abre localmente e o build é produzido.
- A CLI apresenta a ajuda.
- O endpoint de saúde responde sem serviços externos.
- Os testes iniciais verificam inicialização e comportamento de saúde/estado vazio.
- O código e a documentação não afirmam que regras futuras já funcionam.

**Commit proposto:**

    chore: scaffold DateGate workspace

    Prepara a estrutura, os testes iniciais e a documentação do projeto.

**Teste manual:** executar instalação, ajuda da CLI, endpoint de saúde e servidor do frontend conforme o README.

**Encerramento:** o primeiro ciclo termina no commit inicial de M0, acompanhado de um roteiro de validação local.

### M1 — Ingestão e normalização explícita

**Entregáveis:**

- Contratos de clientes, pedidos e configuração.
- Leitura de CSV com valores preservados como texto.
- Validação estrutural e limites.
- Normalização rastreável.
- Fixtures de entradas válidas e inválidas.

**Aceite:**

- IDs mantêm zeros à esquerda.
- Datas e decimais obedecem à configuração.
- Arquivos malformados são distinguidos de linhas inválidas.
- Transformações são observáveis e testadas.

**Commit proposto:**

    feat: add CSV ingestion and normalization

    Implementa a leitura dos lotes e a normalização rastreável dos campos.

**Teste manual:** executar o [exemplo Python](README.md#ingestão-de-um-lote) e conferir o ID, o intervalo de linhas físicas e as transformações. Rodar `uv run --locked pytest tests/python/test_ingestion.py tests/python/test_csv_reader.py -v` para conferir cabeçalhos, formatos e limites.

### M2 — Motor de validação e relatório

**Entregáveis:**

- Regras de campos, duplicatas e referências com DuckDB.
- Separação entre erros e avisos.
- Contrato de relatório e JSON Schema.
- Contagens, origem dos problemas e ordenação estável.
- Testes de invariantes e integração.

**Aceite:**

- Todas as duplicatas são identificadas.
- Referências a clientes inexistentes ou inválidos são diferenciadas.
- Contagens fecham e não há rejeitados entre os aceitos.
- Execuções equivalentes produzem o mesmo conteúdo semântico.

**Commit proposto:**

    feat: validate datasets and generate reports

    Adiciona as regras de consistência e os relatórios reproduzíveis.

**Teste manual:** validar `examples/valid/` e `examples/inconsistent/` pelo [exemplo Python](README.md). No lote inconsistente, conferir 4 clientes e 7 pedidos rejeitados, incluindo referências a clientes ausentes, duplicados e inválidos.

**Encerramento do ciclo:** após M1 e M2, enviar no chat os dois commits, o que mudou e os comandos para validar o motor.

### M3 — CLI completa, exportações e exemplos

**Entregáveis:**

- Comando de validação local.
- Códigos de saída documentados.
- Exportações e metadados separados.
- Geração dos exemplos para a demonstração.
- Manifesto dos relatórios públicos.

**Aceite:**

- CLI gera todas as saídas sem modificar as entradas.
- Resultado com dados inválidos é distinguido de erro de execução.
- Arquivos exportados correspondem ao relatório.
- A geração de exemplos falha quando uma expectativa conhecida é violada.
- CSVs de exportação tratam células textuais perigosas para planilhas.

**Commit proposto:**

    feat: export validation results through the CLI

    Completa a CLI, as exportações e os lotes de demonstração.

**Teste manual:** executar lotes válido e inválido, conferir o código de saída e abrir as exportações.

### M4 — Interface de exploração dos relatórios

**Entregáveis:**

- Resumo, tabela, filtros, ordenação e paginação.
- Detalhe do problema e comparação de valores.
- Seletor de lote e comparação de relatórios previamente gerados.
- Downloads.
- Estados de erro e incompatibilidade do contrato.
- Layout responsivo e testes de componentes/E2E.

**Aceite:**

- Dados apresentados vêm do relatório produzido pelo motor.
- O usuário chega de um indicador até a linha problemática.
- Filtros não alteram as contagens globais silenciosamente.
- Downloads correspondem ao lote selecionado.
- Navegação funciona com teclado e em largura de celular.
- O site funciona sem uma API local iniciada.

**Commit proposto:**

    feat: build the report exploration interface

    Implementa a navegação dos lotes, os filtros e os detalhes de validação.

**Teste manual:** localizar um erro conhecido, alternar filtros, abrir e fechar o detalhe, trocar de lote e baixar as saídas.

**Encerramento do ciclo:** após M3 e M4, enviar os dois commits e um roteiro de validação da interface.

### M5 — API local e equivalência entre interfaces

**Entregáveis:**

- Endpoint local de validação de dois arquivos.
- Mesmo motor e contrato usados pela CLI.
- Tratamento de entradas malformadas e limites.
- Exemplos de requisição e documentação OpenAPI.
- Testes de integração HTTP.

**Aceite:**

- CLI e API produzem o mesmo relatório semântico para os mesmos insumos.
- Dados rejeitados retornam um relatório normal.
- Entrada malformada retorna erro de cliente com motivo claro.
- Excesso de bytes retorna erro apropriado, antes do processamento completo.
- Falhas internas não expõem stack traces no corpo HTTP.
- API inicia em `127.0.0.1` e não exige credenciais externas.

**Commit proposto:**

    feat: expose the validation engine through a local API

    Disponibiliza a API local com limites e testes de equivalência.

**Teste manual:** enviar um lote válido e um inválido pela documentação interativa e comparar as respostas com a CLI.

### M6 — Build estático e documentação de entrega

**Entregáveis:**

- Pipeline que testa, gera relatórios e constrói o frontend.
- Verificação do contrato antes do build.
- Artefato estático reproduzível.
- READMEs completos e equivalentes.
- Roteiro de demonstração, documentação de arquitetura e limites.
- Instruções de publicação gratuita e subdomínio.
- Publicação somente quando solicitada no ciclo de implementação.

**Aceite:**

- Uma instalação limpa reproduz os exemplos e o build.
- Nenhum serviço Azure ou backend permanente participa do fluxo.
- A interface construída não contém URLs locais como dependência de produção.
- O endereço público, caso configurado, é conferido antes de ser declarado disponível.
- READMEs distinguem demonstração pública, CLI e API local.
- Recursos e cotas gratuitos são reconferidos antes da publicação.
- Não há dados pessoais, segredos, arquivos temporários ou atribuição indevida no histórico.

**Commit proposto:**

    ci: prepare the static demo and release documentation

    Consolida o pipeline, a demonstração estática e os guias de execução.

**Teste manual:** gerar o build do zero, abrir o preview e repetir a jornada principal com o backend desligado.

**Encerramento do ciclo:** após M5 e M6, apresentar os commits, verificações realizadas e limitações remanescentes.

## 10. Política de commits, push e retomada

### Formato

Aplicar Conventional Commits:

    <type>(<scope opcional>): <título em inglês>

    <descrição curta em pt-BR>

- Título objetivo, com verbo claro, preferencialmente em até 72 caracteres.
- Corpo de uma ou duas frases curtas.
- Tipos adequados ao conteúdo: `chore`, `feat`, `fix`, `test`, `docs`, `refactor` ou `ci`.
- Exatamente um commit por milestone concluído.
- Incluir no commit os testes e a documentação referentes àquela entrega.
- Evitar commits intermediários de tentativa e mensagens genéricas.
- Não declarar conclusão de um milestone com verificações necessárias falhando.

### Autoria e atribuição

**Sob hipótese alguma incluir IA como co-author ou collaborator.**

A regra se aplica a mensagens de commit, trailers, descrições de PR, READMEs, créditos e metadados de atribuição controlados pelo projeto.

- Não adicionar `Co-authored-by` de assistentes ou ferramentas.
- Não adicionar assinaturas automáticas ou textos de geração por ferramentas.
- Usar identidade Git válida do proprietário, confirmada no ambiente ou pelo usuário.
- Não publicar com identidade genérica de ferramenta por acidente.
- Se precisar configurar a identidade, limitar a configuração a este repositório.
- Não inventar nome ou e-mail e não expor endereço privado em documentação.

### Sequência de trabalho durante a implementação

1. Ler este plano, as instruções do repositório e o estado atual do Git.
2. Confirmar o milestone ativo e preservar alterações preexistentes.
3. Implementar o escopo e os testes pertinentes.
4. Atualizar documentação e o checklist.
5. Executar as verificações necessárias.
6. Revisar o diff e o conteúdo que será incluído.
7. Criar o único commit do milestone.
8. Fazer push para a branch acordada e conferir o resultado.
9. Verificar a execução do CI correspondente.
10. Ao completar o ciclo, comunicar a entrega no chat e aguardar a validação do usuário antes do ciclo seguinte.

No repositório vazio, a branch inicial prevista é `main`, salvo configuração ou instrução posterior diferente.

Não usar force-push, reescrever histórico publicado ou descartar mudanças do usuário para manter artificialmente a contagem de commits. Se uma falha aparecer após o push, registrar o problema e tratá-lo como um marco corretivo documentado antes de avançar.

## 11. Roteiro de validação e comunicação

Os comandos abaixo descrevem a interface de desenvolvimento prevista para o MVP. O [README](README.md) registra os comandos disponíveis e verificados no milestone atual.

### Ambiente

    uv sync --locked --extra api --group dev
    npm --prefix web ci

### Verificações

    uv run --locked ruff check .
    uv run --locked pytest
    npm --prefix web run lint
    npm --prefix web run typecheck
    npm --prefix web run test -- --run
    npm --prefix web run build
    npm --prefix web run test:e2e

O README mostra a instalação do Chromium do Playwright e a execução da checagem de tipos com mypy.

### Execução local

    uv run dategate --help
    uv run dategate validate --customers examples/valid/customers.csv --orders examples/valid/orders.csv --rules rules/customers-orders.v1.json --output artifacts/valid
    uv run dategate demo --output web/public/reports
    npm --prefix web run dev
    uv run uvicorn dategate.api:app --host 127.0.0.1 --port 8000

A API e o frontend usam terminais separados. O README deve mostrar o endereço efetivo exibido pelo servidor de desenvolvimento.

### Códigos de saída da validação

| Código | Significado |
| --- | --- |
| `0` | Execução concluída, sem registros rejeitados. Avisos são permitidos. |
| `1` | Execução concluída com registros rejeitados e relatório disponível. |
| `2` | Entrada, configuração ou uso do comando inválido. |
| `3` | Falha interna inesperada. |

A CI deve reconhecer explicitamente resultados inválidos esperados nos fixtures. Não usar supressão genérica de erros para fazer o pipeline passar.

### Mensagem ao terminar cada ciclo

Informar no chat:

- Milestones concluídos e objetivo de cada entrega.
- Commit e link de cada milestone.
- Resultado do push e das verificações.
- Comandos exatos para instalar, executar e testar.
- Arquivo ou cenário a experimentar.
- Resultado esperado e sinais de um possível bug.
- Limitações conhecidas e próximo ciclo previsto.

Manter a mensagem prática. O usuário deve conseguir validar o trabalho sem reconstruir o contexto da conversa.

## 12. Documentação, licença e publicação

### READMEs

`README.md` e `README.en.md` devem oferecer:

- Links recíprocos de idioma.
- Problema resolvido e público-alvo.
- Estado atual e funcionalidades efetivamente concluídas.
- Capturas reais da interface quando ela existir.
- Demonstração pública, apenas após estar publicada.
- Pré-requisitos e instalação com lockfiles.
- CLI, API local e geração da demonstração.
- Exemplos de arquivos e resultados.
- Testes e interpretação dos códigos de saída.
- Arquitetura resumida e limites.
- Política de dados de demonstração.
- Licença MIT e autoria do projeto.

Atualizar ambos quando houver mudança funcional relevante. Não deixar a versão inglesa desatualizada nem publicar instruções de funcionalidades ainda inexistentes.

### Licença MIT

Adicionar `LICENSE` na raiz com o texto integral da MIT e:

    Copyright (c) 2026 Alexandre Gaia

Preservar os avisos exigidos pelas dependências e por eventuais fontes ou ícones redistribuídos.

### Publicação gratuita

- Preferência inicial: Cloudflare Pages Free para o build estático.
- Alternativa: GitHub Pages, observando roteamento e publicação.
- Usar rotas compatíveis com hospedagem estática e testar acesso direto e recarga.
- Não incluir Functions, endpoints serverless ou bancos externos no caminho público do MVP.
- Limitar retenção de artefatos e manter os pacotes de demonstração pequenos.
- Conferir cotas e configurar bloqueio de consumo excedente em produtos medidos.
- Não tratar créditos promocionais ou temporários como base de hospedagem permanente.
- Um possível subdomínio é `dategate.alexandregaia.me`; ele permanece apenas uma proposta até a configuração efetiva.
- Não modificar os registros DNS do Bora ou do portfólio.
- A reutilização do domínio não elimina sua renovação normal.

### Referências de infraestrutura

Referências consultadas para a arquitetura proposta; conferir as regras vigentes antes de publicar:

- [Cloudflare Pages: preço de arquivos estáticos](https://developers.cloudflare.com/pages/functions/pricing/).
- [Cloudflare Pages: limites](https://developers.cloudflare.com/pages/platform/limits/).
- [Cloudflare Pages: subdomínios e DNS](https://developers.cloudflare.com/pages/configuration/custom-domains/).
- [GitHub Actions: cobrança e runners públicos](https://docs.github.com/en/billing/concepts/product-billing/github-actions).
- [GitHub: franquias dos planos](https://docs.github.com/en/billing/reference/product-usage-included).
- [GitHub Actions: eventos e limitações de agendamento](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows).

## 13. Checklist de progresso

### Planejamento

- [x] Objetivo, restrições e arquitetura definidos neste documento.
- [x] Direção visual e critérios de qualidade descritos.
- [x] Regras de commits e cadência registradas.
- [x] Escopo do primeiro ciclo limitado ao scaffold e ao commit local de M0.

### Implementação

- [x] M0 — Scaffold e fundação.
- [x] Validação do usuário após M0.
- [x] M1 — Ingestão e normalização.
- [x] M2 — Motor de validação e relatório.
- [x] Validação do usuário após M1 e M2.
- [x] M3 — CLI, exportações e exemplos.
- [x] M4 — Interface de exploração.
- [ ] Validação do usuário após M3 e M4.
- [x] M5 — API local.
- [x] M6 — Build estático e documentação.
- [ ] Validação do usuário após M5 e M6.
- [ ] Publicação, quando solicitada e configurada.

### Definição de pronto do MVP

- [x] Motor executa sobre arquivos locais com comportamento documentado.
- [x] Regras, conversões, duplicatas e referências têm testes relevantes.
- [x] Relatórios são rastreáveis e semanticamente reproduzíveis.
- [x] CLI e API local usam o mesmo motor.
- [x] Interface apresenta resultados reais dos exemplos processados.
- [x] Build estático é reproduzível e funciona sem backend permanente.
- [x] Fluxos essenciais foram verificados com teclado e em celular.
- Resultado do CI de cada commit entregue no [GitHub Actions](https://github.com/coder-gaia/DateGate/actions/workflows/ci.yml).
- [x] READMEs em pt-BR e inglês estão equivalentes.
- [x] Licença MIT está presente.
- [x] Histórico segue os milestones e Conventional Commits.
- [x] Nenhuma atribuição de coautoria ou colaboração à IA foi adicionada.
- [x] Usuário recebeu um roteiro reproduzível de validação no chat.
