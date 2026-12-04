import { type KeyboardEvent, useEffect, useRef, useState } from 'react';
import { type Detail, ReportDetail } from './ReportDetail';
import { type IssueFilters, IssuesView, type RecordFilters, RecordsView } from './ReportTables';
import { CompareView, LoadNotice, type Metric, SummaryView } from './ReportViews';
import {
  loadManifest,
  type Manifest,
  type ManifestBatch,
  type Report,
  reportAssetUrl,
} from './report-data';
import { failure, type LoadState, useReport } from './report-load';

const tabs = [
  ['resumo', 'Resumo'],
  ['problemas', 'Problemas'],
  ['registros', 'Registros'],
  ['comparar', 'Comparar lotes'],
] as const;

type View = (typeof tabs)[number][0];
const defaultIssueFilters: IssueFilters = { query: '', dataset: 'all', severity: 'all' };
const defaultRecordFilters: RecordFilters = { query: '', dataset: 'all', status: 'all' };

function viewFromUrl(): View {
  const hash = window.location.hash.slice(1);
  return tabs.find(([key]) => key === hash)?.[0] ?? 'resumo';
}

function Workspace({
  report,
  batch,
  batches,
}: {
  report: Report;
  batch: ManifestBatch;
  batches: ManifestBatch[];
}) {
  const [view, setView] = useState(viewFromUrl);
  const [issueFilters, setIssueFilters] = useState(defaultIssueFilters);
  const [recordFilters, setRecordFilters] = useState(defaultRecordFilters);
  const [detail, setDetail] = useState<{ selection: Detail; trigger: HTMLButtonElement }>();
  const tabButtons = useRef<Partial<Record<View, HTMLButtonElement>>>({});

  useEffect(() => {
    const syncView = () => setView(viewFromUrl());
    window.addEventListener('hashchange', syncView);
    return () => window.removeEventListener('hashchange', syncView);
  }, []);

  function visit(next: View, focus = false) {
    setView(next);
    if (window.location.hash !== `#${next}`) window.location.hash = next;
    if (focus) tabButtons.current[next]?.focus();
  }

  function tabKey(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let target: number;
    switch (event.key) {
      case 'ArrowRight':
        target = (index + 1) % tabs.length;
        break;
      case 'ArrowLeft':
        target = (index + tabs.length - 1) % tabs.length;
        break;
      case 'Home':
        target = 0;
        break;
      case 'End':
        target = tabs.length - 1;
        break;
      default:
        return;
    }
    event.preventDefault();
    visit(tabs[target][0], true);
  }

  function openMetric(metric: Metric) {
    if (metric === 'warnings') {
      setIssueFilters({ ...defaultIssueFilters, severity: 'warning' });
      visit('problemas', true);
    } else {
      setRecordFilters({ ...defaultRecordFilters, status: metric === 'total' ? 'all' : metric });
      visit('registros', true);
    }
  }

  return (
    <>
      <div className="tabs" role="tablist" aria-label="Visões do relatório">
        {tabs.map(([key, title], index) => (
          <button
            key={key}
            type="button"
            role="tab"
            id={`tab-${key}`}
            aria-controls="report-view"
            aria-selected={view === key}
            tabIndex={view === key ? 0 : -1}
            ref={(element) => {
              if (element) tabButtons.current[key] = element;
            }}
            onClick={() => visit(key)}
            onKeyDown={(event) => tabKey(event, index)}
          >
            {title}
          </button>
        ))}
      </div>
      <div
        className="workspace"
        role="tabpanel"
        id="report-view"
        aria-labelledby={`tab-${view}`}
        tabIndex={0}
      >
        {view === 'resumo' && <SummaryView report={report} batch={batch} onMetric={openMetric} />}
        {view === 'problemas' && (
          <IssuesView
            report={report}
            filters={issueFilters}
            onFilters={setIssueFilters}
            download={reportAssetUrl(batch.downloads.issues)}
            onDetail={(issue, trigger) =>
              setDetail({ selection: { kind: 'issue', issue }, trigger })
            }
          />
        )}
        {view === 'registros' && (
          <RecordsView
            report={report}
            filters={recordFilters}
            onFilters={setRecordFilters}
            onDetail={(row, trigger) => setDetail({ selection: { kind: 'record', row }, trigger })}
          />
        )}
        {view === 'comparar' && <CompareView current={report} batch={batch} batches={batches} />}
      </div>
      {detail && (
        <ReportDetail
          detail={detail.selection}
          report={report}
          trigger={detail.trigger}
          onClose={() => setDetail(undefined)}
          onSelect={(selection) => setDetail({ ...detail, selection })}
        />
      )}
    </>
  );
}

export function App() {
  const [revision, setRevision] = useState(0);
  const [manifest, setManifest] = useState<{ revision: number; state: LoadState<Manifest> }>();
  const [batchId, setBatchId] = useState<string>();

  useEffect(() => {
    const controller = new AbortController();
    const finish = (state: LoadState<Manifest>) => {
      if (!controller.signal.aborted) setManifest({ revision, state });
    };
    void loadManifest(controller.signal).then(
      (data) => finish(data.batches.length ? { kind: 'ready', data } : { kind: 'missing' }),
      (error: unknown) => finish(failure(error)),
    );
    return () => controller.abort();
  }, [revision]);

  const available: LoadState<Manifest> =
    manifest && manifest.revision === revision ? manifest.state : { kind: 'loading' };
  const batches = available.kind === 'ready' ? available.data.batches : [];
  const batch =
    batches.find((item) => item.id === batchId) ??
    batches.find((item) => item.id === 'inconsistent') ??
    batches[0];
  const { state, retry } = useReport(batch);

  return (
    <>
      <header className="site-header">
        <div className="container site-header__inner">
          <div className="site-brand">
            <span className="brand-mark" aria-hidden="true" />
            <span className="wordmark">DateGate</span>
            <span className="site-header__context">Demonstração</span>
          </div>
          {batch && (
            <label className="batch-select">
              Lote exibido
              <select value={batch.id} onChange={(event) => setBatchId(event.target.value)}>
                {batches.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.title}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      </header>
      <main className="container content">
        <div className="page-heading">
          <div>
            <h1>Relatórios de validação</h1>
            <p>Explore lotes sintéticos. Valide seus próprios CSVs pela CLI local.</p>
          </div>
          {batch && state.kind === 'ready' && (
            <a className="primary" href={reportAssetUrl(batch.report)} download>
              Baixar relatório
            </a>
          )}
        </div>
        {available.kind !== 'ready' ? (
          <LoadNotice state={available} manifest retry={() => setRevision((value) => value + 1)} />
        ) : batch && state.kind === 'ready' ? (
          <Workspace key={batch.id} report={state.data} batch={batch} batches={batches} />
        ) : (
          <LoadNotice
            state={{ kind: state.kind === 'ready' ? 'missing' : state.kind }}
            retry={retry}
          />
        )}
      </main>
    </>
  );
}
