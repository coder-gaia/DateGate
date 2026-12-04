import { useState } from 'react';
import { type DownloadKind, type ManifestBatch, type Report, reportAssetUrl } from './report-data';
import { type LoadState, useReport } from './report-load';
import { datasets, number, totals } from './report-view';

const metrics = [
  { key: 'total', label: 'Registros recebidos' },
  { key: 'accepted', label: 'Aceitos' },
  { key: 'rejected', label: 'Rejeitados' },
  { key: 'warnings', label: 'Avisos' },
] as const;

export type Metric = (typeof metrics)[number]['key'];

const exportLinks: { key: DownloadKind; label: string }[] = [
  { key: 'customers_accepted', label: 'Clientes aceitos' },
  { key: 'orders_accepted', label: 'Pedidos aceitos' },
  { key: 'customers_rejected', label: 'Clientes rejeitados' },
  { key: 'orders_rejected', label: 'Pedidos rejeitados' },
  { key: 'issues', label: 'Problemas do lote' },
];

function metricAction(key: Metric, count: number) {
  const countLabel = number(count);
  if (key === 'total')
    return count === 1 ? 'Ver 1 registro recebido' : `Ver ${countLabel} registros recebidos`;
  if (key === 'accepted')
    return count === 1 ? 'Ver 1 registro aceito' : `Ver ${countLabel} registros aceitos`;
  if (key === 'rejected')
    return count === 1 ? 'Ver 1 registro rejeitado' : `Ver ${countLabel} registros rejeitados`;
  return count === 1 ? 'Ver 1 aviso' : `Ver ${countLabel} avisos`;
}

export function SummaryView({
  report,
  batch,
  onMetric,
}: {
  report: Report;
  batch: ManifestBatch;
  onMetric: (metric: Metric) => void;
}) {
  const total = totals(report);
  return (
    <div className="summary">
      <div className="metrics" aria-label="Contagens globais do lote">
        {metrics.map(({ key, label }) => (
          <button
            type="button"
            key={key}
            className={`metric metric--${key}`}
            aria-label={metricAction(key, total[key])}
            onClick={() => onMetric(key)}
          >
            <span>{label}</span>
            <strong>{number(total[key])}</strong>
          </button>
        ))}
      </div>

      <div className="summary-grid">
        <section className="panel" aria-labelledby="files-heading">
          <div className="panel-heading">
            <div>
              <h2 id="files-heading">Arquivos do lote</h2>
              <p>{batch.title}</p>
            </div>
          </div>
          <div
            className="table-scroll"
            role="region"
            aria-label="Contagens por arquivo"
            tabIndex={0}
          >
            <table className="data-table summary-table" aria-label="Contagens por arquivo">
              <thead>
                <tr>
                  <th scope="col">Arquivo</th>
                  <th scope="col">Recebidos</th>
                  <th scope="col">Aceitos</th>
                  <th scope="col">Rejeitados</th>
                  <th scope="col">Avisos</th>
                </tr>
              </thead>
              <tbody>
                {report.files.map((file) => (
                  <tr key={file.dataset}>
                    <th scope="row">
                      <strong>{datasets[file.dataset]}</strong>
                      <small className="technical">{file.filename}</small>
                    </th>
                    <td>{number(file.summary.total)}</td>
                    <td>{number(file.summary.accepted)}</td>
                    <td>{number(file.summary.rejected)}</td>
                    <td>{number(file.summary.warnings)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="file-footer">
            <span>
              Motor <code>{report.engine_version}</code>
            </span>
            <span>
              Regras <code>{report.rules_version}</code>
            </span>
          </div>
        </section>

        <section className="panel exports" aria-labelledby="exports-heading">
          <div className="panel-heading">
            <div>
              <h2 id="exports-heading">Exportações</h2>
              <p>Arquivos CSV do lote selecionado</p>
            </div>
          </div>
          <ul className="downloads">
            {exportLinks.map(({ key, label }) => (
              <li key={key}>
                <a href={reportAssetUrl(batch.downloads[key])} download>
                  {label}
                </a>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}

export function LoadNotice({
  state,
  manifest = false,
  retry,
}: {
  state: Exclude<LoadState<unknown>, { kind: 'ready' }>;
  manifest?: boolean;
  retry: () => void;
}) {
  if (state.kind === 'loading') {
    return (
      <div className="panel notice" role="status">
        <h2>{manifest ? 'Carregando lotes…' : 'Carregando relatório…'}</h2>
      </div>
    );
  }
  const title =
    state.kind === 'incompatible'
      ? 'Dados incompatíveis'
      : state.kind === 'missing' && manifest
        ? 'Nenhum lote disponível'
        : 'Relatório indisponível';
  const message =
    state.kind === 'incompatible'
      ? 'Os dados publicados têm um formato ou uma versão incompatível com esta interface.'
      : state.kind === 'missing' && manifest
        ? 'Os relatórios de demonstração ainda não estão disponíveis.'
        : 'Confira a disponibilidade dos arquivos publicados e tente novamente.';
  return (
    <section className="panel notice" aria-label={title}>
      <div role={state.kind === 'missing' && manifest ? 'status' : 'alert'}>
        <h2>{title}</h2>
        <p>{message}</p>
      </div>
      <button type="button" className="control" onClick={retry}>
        Tentar novamente
      </button>
    </section>
  );
}

function Configuration({ report }: { report: Report }) {
  return (
    <dl className="metadata">
      <div>
        <dt>Motor</dt>
        <dd>
          <code>{report.engine_version}</code>
        </dd>
      </div>
      <div>
        <dt>Esquema</dt>
        <dd>
          <code>{report.schema_version}</code>
        </dd>
      </div>
      <div>
        <dt>Regras</dt>
        <dd>
          <code>{report.rules_version}</code>
        </dd>
      </div>
      <div>
        <dt>Configuração (SHA-256)</dt>
        <dd>
          <code>{report.configuration_sha256}</code>
        </dd>
      </div>
      {report.files.map((file) => (
        <div key={file.dataset}>
          <dt>
            {datasets[file.dataset]} · {file.filename} (SHA-256)
          </dt>
          <dd>
            <code>{file.sha256}</code>
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function CompareView({
  current,
  batch,
  batches,
}: {
  current: Report;
  batch: ManifestBatch;
  batches: ManifestBatch[];
}) {
  const [otherId, setOtherId] = useState<string>();
  const alternatives = batches.filter((item) => item.id !== batch.id);
  const other = alternatives.find((item) => item.id === otherId) ?? alternatives[0];
  const { state, retry } = useReport(other);
  const original = totals(current);

  return (
    <section className="panel comparison" aria-labelledby="compare-heading">
      <div className="panel-heading">
        <div>
          <h2 id="compare-heading">Comparar lotes</h2>
        </div>
      </div>
      {other ? (
        <>
          <div className="filters compare-filter">
            <label className="filter">
              Lote para comparar
              <select value={other.id} onChange={(event) => setOtherId(event.target.value)}>
                {alternatives.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.title}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {state.kind === 'ready' ? (
            <>
              <div
                className="table-scroll"
                role="region"
                aria-label="Comparação de contagens"
                tabIndex={0}
              >
                <table className="data-table compare-table" aria-label="Comparação de contagens">
                  <thead>
                    <tr>
                      <th scope="col">Contagem</th>
                      <th scope="col">{batch.title}</th>
                      <th scope="col">{other.title}</th>
                      <th scope="col" title="Lote comparado menos o lote exibido">
                        Diferença
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {metrics.map(({ key, label }) => {
                      const compared = totals(state.data)[key];
                      const delta = compared - original[key];
                      return (
                        <tr key={key}>
                          <th scope="row">{label}</th>
                          <td>{number(original[key])}</td>
                          <td>{number(compared)}</td>
                          <td>
                            {delta > 0 ? '+' : ''}
                            {number(delta)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <div className="comparison-metadata">
                <section>
                  <h3>{batch.title}</h3>
                  <Configuration report={current} />
                </section>
                <section>
                  <h3>{other.title}</h3>
                  <Configuration report={state.data} />
                </section>
              </div>
            </>
          ) : (
            <LoadNotice state={state} retry={retry} />
          )}
        </>
      ) : (
        <p className="table-empty" role="status">
          Nenhum outro lote disponível para comparação.
        </p>
      )}
    </section>
  );
}
