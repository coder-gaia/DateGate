# Arquitetura do DateGate

```mermaid
flowchart LR
    CLI[CLI local] --> Motor[Motor Python]
    API[API FastAPI local] --> Motor
    Motor --> SQL[DuckDB em memória]
    Motor --> Resultados[Relatório JSON e exportações CSV]
    Exemplos[CSVs sintéticos] --> Motor
    Resultados --> Build[Build estático]
    Build --> Navegador[React no navegador]
```

## Motor e interfaces locais

A configuração JSON define o mapeamento de colunas, os formatos, os marcadores de nulo e os limites de cada lote. A ingestão registra o SHA-256 dos bytes de entrada e mantém os valores originais, o índice lógico de cada registro e seu intervalo de linhas físicas. As normalizações registram cada alteração de valor.

O motor valida os campos e usa DuckDB em memória para localizar chaves duplicadas e referências inválidas. Todas as ocorrências duplicadas recebem erro. Um pedido pode apontar para um cliente ausente, duplicado ou presente com erros, com a origem relacionada disponível quando existe. Avisos ficam no relatório e registros com pelo menos um erro são rejeitados.

A CLI e a API chamam o mesmo motor. A CLI grava o resultado de cada execução em uma pasta própria. O JSON mantém valores e transformações, os CSVs servem para inspeção e os horários e a duração ficam em `execution.json`. A API recebe dois CSVs e a configuração via multipart e retorna o mesmo contrato JSON.

## Contrato e demonstração

O relatório versionado é serializado em UTF-8, com chaves ordenadas e registros e problemas em ordem estável. Sua identidade inclui a versão do motor e do esquema, a configuração e os nomes e hashes dos dois arquivos. Datas normalizadas usam ISO e decimais são representados como texto no JSON para preservar a precisão.

O [schema compartilhado](../shared/schemas/report.v1.schema.json) é gerado a partir do modelo Python. A aplicação React verifica o esquema e lê o manifesto e os relatórios por URLs relativas. As navegações usam fragmentos, como `#problemas`, de modo que a recarga funciona sob um subcaminho. A interface compara os relatórios produzidos pelo motor, e os links apontam para os arquivos do lote selecionado.

Os [exemplos sintéticos](../examples/) alimentam a demonstração e os testes de navegador. Entradas próprias são processadas localmente pela CLI ou pela API. Para regenerar, validar e construir o site, siga o [guia de publicação](publishing.md).

## Limites iniciais

| Entrada | Limite padrão |
| --- | --- |
| Lote | Dois CSVs, um de clientes e um de pedidos |
| Cada CSV | 5 MiB, 10.000 registros de dados e 30 colunas |
| Campo `rules` na API | 64 KiB de JSON UTF-8 |
| Requisição multipart da API | 10 MiB + 128 KiB, incluindo a configuração e os delimitadores do multipart |

Na CLI, os limites dos CSVs são configuráveis. A API aplica os limites da tabela como tetos e aceita valores menores na configuração. Esses limites definem o escopo síncrono do MVP.
