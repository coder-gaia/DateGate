import { useLayoutEffect, useRef } from 'react';
import type { Issue, Report, ReportTransformation, SourceLocation } from './report-data';
import {
  datasets,
  fieldLabel,
  type RecordRow,
  sourceLabel,
  statuses,
  valueLabel,
} from './report-view';

export type Detail = { kind: 'issue'; issue: Issue } | { kind: 'record'; row: RecordRow };

function findRow(report: Report, location: SourceLocation): RecordRow | undefined {
  const file = report.files.find((item) => item.dataset === location.dataset);
  const record = file?.records.find((item) => item.index === location.record_index);
  return file && record ? { file, record } : undefined;
}

function Values({
  title,
  values,
  labels = false,
}: {
  title: string;
  values: Record<string, string | null>;
  labels?: boolean;
}) {
  return (
    <section className="value-panel">
      <h3>{title}</h3>
      <dl className="metadata">
        {Object.entries(values).map(([field, value]) => (
          <div key={field}>
            <dt>{labels ? fieldLabel(field) : field}</dt>
            <dd>
              <code>{valueLabel(value)}</code>
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function Steps({ steps }: { steps: ReportTransformation[] }) {
  if (!steps.length) return null;
  return (
    <section className="detail-section">
      <h3>Transformações</h3>
      <ol className="steps">
        {steps.map((step, index) => (
          <li key={`${step.field}:${step.rule}:${index}`}>
            <strong>{fieldLabel(step.field)}</strong>
            <code>{step.rule}</code>
            <div className="step-change">
              <code aria-label="Antes">{valueLabel(step.before)}</code>
              <span aria-hidden="true">→</span>
              <code aria-label="Depois">{valueLabel(step.after)}</code>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

type DetailProps = {
  detail: Detail;
  report: Report;
  trigger: HTMLButtonElement;
  onClose: () => void;
  onSelect: (detail: Detail) => void;
};

export function ReportDetail({ detail, report, trigger, onClose, onSelect }: DetailProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  useLayoutEffect(() => {
    const element = dialog.current;
    if (!element) return;
    if (typeof element.showModal === 'function') element.showModal();
    else element.setAttribute('open', '');
    closeButton.current?.focus();
    return () => {
      if (typeof element.close === 'function') element.close();
      else element.removeAttribute('open');
      if (trigger.isConnected) trigger.focus();
    };
  }, [trigger]);

  const issue = detail.kind === 'issue' ? detail.issue : undefined;
  const row = detail.kind === 'record' ? detail.row : findRow(report, detail.issue.location);
  const record = row?.record;
  const location =
    detail.kind === 'issue'
      ? detail.issue.location
      : {
          dataset: detail.row.file.dataset,
          record_index: detail.row.record.index,
          line_start: detail.row.record.line_start,
          line_end: detail.row.record.line_end,
        };
  const recordIssues =
    detail.kind === 'record'
      ? report.issues.filter(
          (item) =>
            item.location.dataset === location.dataset &&
            item.location.record_index === location.record_index,
        )
      : [];
  const title = issue ? 'Detalhe do problema' : 'Detalhe do registro';
  const openDetail = (selected: Detail) => {
    onSelect(selected);
    closeButton.current?.focus();
  };

  return (
    <dialog
      ref={dialog}
      className="detail-dialog"
      aria-labelledby="detail-title"
      aria-modal="true"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <div className="dialog-top">
        <h2 id="detail-title">{title}</h2>
        <button
          ref={closeButton}
          className="control"
          type="button"
          aria-label="Fechar detalhe"
          onClick={onClose}
        >
          Fechar <span aria-hidden="true">×</span>
        </button>
      </div>
      <div className="dialog-body">
        <p className="source-line">
          {datasets[location.dataset]} {row && <code>{row.file.filename}</code>}
          <span>
            Registro {location.record_index} · {sourceLabel(location.line_start, location.line_end)}
          </span>
        </p>
        {issue ? (
          <>
            <div className="detail-problem">
              <span className={`pill ${issue.severity}`}>
                {issue.severity === 'error' ? 'Erro' : 'Aviso'}
              </span>
              <p>{issue.message}</p>
              <code>{issue.code}</code>
            </div>
            <div className="values-grid">
              <Values
                title="Valor original"
                values={{ [issue.source_column ?? issue.field]: issue.original_value }}
              />
              <Values
                title="Valor normalizado"
                values={{
                  [issue.field]:
                    record && Object.hasOwn(record.normalized, issue.field)
                      ? record.normalized[issue.field]
                      : null,
                }}
                labels
              />
            </div>
            <Steps
              steps={record?.transformations.filter((step) => step.field === issue.field) ?? []}
            />
            {issue.related.length > 0 && (
              <section className="detail-section">
                <h3>Registros relacionados</h3>
                <ul className="related-list">
                  {issue.related.map((item) => {
                    const related = findRow(report, item);
                    const label = `${datasets[item.dataset]}, registro ${item.record_index} · ${sourceLabel(item.line_start, item.line_end)}`;
                    return (
                      <li key={`${item.dataset}:${item.record_index}`}>
                        {related ? (
                          <button
                            type="button"
                            className="quiet-link"
                            onClick={() => openDetail({ kind: 'record', row: related })}
                          >
                            {label}
                          </button>
                        ) : (
                          label
                        )}
                      </li>
                    );
                  })}
                </ul>
              </section>
            )}
            {row && (
              <button
                type="button"
                className="control"
                onClick={() => openDetail({ kind: 'record', row })}
              >
                Ver registro completo
              </button>
            )}
          </>
        ) : (
          record && (
            <>
              <span className={`pill ${record.status}`}>{statuses[record.status]}</span>
              <div className="values-grid">
                <Values title="Valores originais" values={record.original} />
                <Values title="Valores normalizados" values={record.normalized} labels />
              </div>
              <Steps steps={record.transformations} />
              {recordIssues.length > 0 && (
                <section className="detail-section">
                  <h3>Problemas do registro</h3>
                  <ul className="related-list">
                    {recordIssues.map((item) => (
                      <li key={`${item.field}:${item.code}`}>
                        <button
                          type="button"
                          className="quiet-link"
                          onClick={() => openDetail({ kind: 'issue', issue: item })}
                        >
                          {fieldLabel(item.field)} · {item.message}
                        </button>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </>
          )
        )}
      </div>
    </dialog>
  );
}
