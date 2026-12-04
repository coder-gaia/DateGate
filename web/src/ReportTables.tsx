import { type ReactNode, useMemo, useState } from 'react';
import type { DatasetKind, Issue, Report } from './report-data';
import {
  datasets,
  fieldLabel,
  number,
  type RecordRow,
  rowId,
  severities,
  sourceLabel,
  statuses,
  valueLabel,
} from './report-view';

const PAGE_SIZE = 8;
const collator = new Intl.Collator('pt-BR', { numeric: true, sensitivity: 'base' });

export type IssueFilters = {
  query: string;
  dataset: 'all' | DatasetKind;
  severity: 'all' | Issue['severity'];
};
export type RecordFilters = {
  query: string;
  dataset: 'all' | DatasetKind;
  status: 'all' | keyof typeof statuses;
};
type SortValue = string | number;
type Column<T> = {
  id: string;
  label: string;
  value?: (row: T) => SortValue;
  render: (row: T) => ReactNode;
};

function searchable(value: string) {
  return value
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLocaleLowerCase('pt-BR');
}

function matches(query: string, values: (string | null | undefined)[]) {
  return !query || values.some((value) => value != null && searchable(value).includes(query));
}

function compare(left: SortValue, right: SortValue) {
  if (typeof left === 'number' && typeof right === 'number') return left - right;
  return collator.compare(String(left), String(right));
}

function SourceIndex({ index, start, end }: { index: number; start: number; end: number }) {
  return (
    <>
      <span className="technical">{index}</span>
      <small>{sourceLabel(start, end)}</small>
    </>
  );
}

type TableProps<T> = {
  label: string;
  rows: T[];
  columns: Column<T>[];
  rowKey: (row: T) => string;
  filters: string;
  empty: string;
};

function PagedTable<T>({ label, rows, columns, rowKey, filters, empty }: TableProps<T>) {
  const [sort, setSort] = useState<{ id: string; descending: boolean } | null>(null);
  const [position, setPosition] = useState({ page: 1, filters });
  const sortBy = columns.find(({ id }) => id === sort?.id)?.value;
  const ordered = sortBy
    ? [...rows].sort(
        (left, right) => compare(sortBy(left), sortBy(right)) * (sort?.descending ? -1 : 1),
      )
    : rows;
  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const page = position.filters === filters ? Math.min(position.page, pages) : 1;
  const start = (page - 1) * PAGE_SIZE;

  if (!rows.length)
    return (
      <p className="table-empty" role="status">
        {empty}
      </p>
    );

  return (
    <>
      <div className="table-scroll" role="region" aria-label={label} tabIndex={0}>
        <table className="data-table" aria-label={label}>
          <thead>
            <tr>
              {columns.map((column) => (
                <th
                  key={column.id}
                  scope="col"
                  aria-sort={
                    sort?.id === column.id
                      ? sort.descending
                        ? 'descending'
                        : 'ascending'
                      : undefined
                  }
                >
                  {column.value ? (
                    <button
                      type="button"
                      className="sort-button"
                      aria-label={`Ordenar por ${column.label}`}
                      onClick={() => {
                        setSort({
                          id: column.id,
                          descending: sort?.id === column.id && !sort.descending,
                        });
                        setPosition({ page: 1, filters });
                      }}
                    >
                      {column.label}
                      <span aria-hidden="true">
                        {sort?.id === column.id ? (sort.descending ? '↓' : '↑') : '↕'}
                      </span>
                    </button>
                  ) : (
                    column.label
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ordered.slice(start, start + PAGE_SIZE).map((row) => (
              <tr key={rowKey(row)}>
                {columns.map((column) => (
                  <td key={column.id}>{column.render(row)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="table-footer">
        <span aria-live="polite">
          {number(start + 1)}–{number(Math.min(start + PAGE_SIZE, rows.length))} de{' '}
          {number(rows.length)}
        </span>
        <div className="pager" aria-label="Paginação">
          <button
            type="button"
            className="control"
            disabled={page === 1}
            onClick={() => setPosition({ page: page - 1, filters })}
          >
            Anterior
          </button>
          <span>
            Página {number(page)} de {number(pages)}
          </span>
          <button
            type="button"
            className="control"
            disabled={page === pages}
            onClick={() => setPosition({ page: page + 1, filters })}
          >
            Próxima
          </button>
        </div>
      </div>
    </>
  );
}

function FileFilter({
  value,
  onChange,
}: {
  value: 'all' | DatasetKind;
  onChange: (value: 'all' | DatasetKind) => void;
}) {
  return (
    <label className="filter">
      Arquivo
      <select
        value={value}
        onChange={(event) => onChange(event.target.value as 'all' | DatasetKind)}
      >
        <option value="all">Todos</option>
        <option value="customers">{datasets.customers}</option>
        <option value="orders">{datasets.orders}</option>
      </select>
    </label>
  );
}

type IssuesProps = {
  report: Report;
  filters: IssueFilters;
  onFilters: (filters: IssueFilters) => void;
  onDetail: (issue: Issue, trigger: HTMLButtonElement) => void;
  download: string;
};

export function IssuesView({ report, filters, onFilters, onDetail, download }: IssuesProps) {
  const query = searchable(filters.query.trim());
  const files = Object.fromEntries(report.files.map((file) => [file.dataset, file.filename]));
  const rows = report.issues.filter(
    (issue) =>
      (filters.dataset === 'all' || issue.location.dataset === filters.dataset) &&
      (filters.severity === 'all' || issue.severity === filters.severity) &&
      matches(query, [
        issue.code,
        issue.message,
        issue.original_value,
        issue.field,
        fieldLabel(issue.field),
        issue.source_column,
        files[issue.location.dataset],
        String(issue.location.record_index),
      ]),
  );
  const columns: Column<Issue>[] = [
    {
      id: 'severity',
      label: 'Gravidade',
      value: (issue) => issue.severity,
      render: (issue) => (
        <span className={`pill ${issue.severity}`}>{severities[issue.severity]}</span>
      ),
    },
    {
      id: 'issue',
      label: 'Problema',
      value: (issue) => issue.code,
      render: (issue) => (
        <>
          <strong>{issue.message}</strong>
          <small className="technical">{issue.code}</small>
        </>
      ),
    },
    {
      id: 'file',
      label: 'Arquivo',
      value: (issue) => files[issue.location.dataset],
      render: (issue) => datasets[issue.location.dataset],
    },
    {
      id: 'index',
      label: 'Registro',
      value: (issue) => issue.location.record_index,
      render: ({ location }) => (
        <SourceIndex
          index={location.record_index}
          start={location.line_start}
          end={location.line_end}
        />
      ),
    },
    {
      id: 'field',
      label: 'Campo',
      value: (issue) => fieldLabel(issue.field),
      render: (issue) => fieldLabel(issue.field),
    },
    {
      id: 'value',
      label: 'Valor original',
      value: (issue) => issue.original_value ?? '',
      render: (issue) => (
        <code className="table-value" title={issue.original_value ?? undefined}>
          {valueLabel(issue.original_value)}
        </code>
      ),
    },
    {
      id: 'action',
      label: 'Detalhe',
      render: (issue) => (
        <button
          type="button"
          className="control detail-button"
          onClick={(event) => onDetail(issue, event.currentTarget)}
        >
          Ver detalhe
        </button>
      ),
    },
  ];

  return (
    <section className="panel" aria-labelledby="issues-heading">
      <div className="panel-heading">
        <div>
          <h2 id="issues-heading">Problemas do lote</h2>
          <p>
            {number(rows.length)} de {number(report.issues.length)} problemas
          </p>
        </div>
        <a className="quiet-link" href={download} download>
          Baixar problemas
        </a>
      </div>
      <div className="filters">
        <label className="filter search-filter">
          Buscar problemas
          <input
            type="search"
            value={filters.query}
            placeholder="Código, campo ou valor"
            onChange={(event) => onFilters({ ...filters, query: event.target.value })}
          />
        </label>
        <label className="filter">
          Gravidade
          <select
            value={filters.severity}
            onChange={(event) =>
              onFilters({ ...filters, severity: event.target.value as IssueFilters['severity'] })
            }
          >
            <option value="all">Todas</option>
            <option value="error">Erro</option>
            <option value="warning">Aviso</option>
          </select>
        </label>
        <FileFilter
          value={filters.dataset}
          onChange={(dataset) => onFilters({ ...filters, dataset })}
        />
      </div>
      <PagedTable
        label="Problemas do lote"
        rows={rows}
        columns={columns}
        filters={JSON.stringify(filters)}
        rowKey={(issue) =>
          `${issue.location.dataset}:${issue.location.record_index}:${issue.field}:${issue.code}`
        }
        empty={
          report.issues.length
            ? 'Nenhum problema corresponde aos filtros.'
            : 'Nenhum problema neste lote.'
        }
      />
    </section>
  );
}

type RecordsProps = {
  report: Report;
  filters: RecordFilters;
  onFilters: (filters: RecordFilters) => void;
  onDetail: (row: RecordRow, trigger: HTMLButtonElement) => void;
};

export function RecordsView({ report, filters, onFilters, onDetail }: RecordsProps) {
  const query = searchable(filters.query.trim());
  const allRows = useMemo(
    () => report.files.flatMap((file) => file.records.map((record) => ({ file, record }))),
    [report],
  );
  const rows = allRows.filter(
    ({ file, record }) =>
      (filters.dataset === 'all' || file.dataset === filters.dataset) &&
      (filters.status === 'all' || record.status === filters.status) &&
      matches(query, [
        file.filename,
        String(record.index),
        ...Object.values(record.normalized),
        ...Object.values(record.original),
      ]),
  );
  const columns: Column<RecordRow>[] = [
    {
      id: 'file',
      label: 'Arquivo',
      value: ({ file }) => datasets[file.dataset],
      render: ({ file }) => (
        <>
          {datasets[file.dataset]}
          <small className="technical">{file.filename}</small>
        </>
      ),
    },
    {
      id: 'index',
      label: 'Registro',
      value: ({ record }) => record.index,
      render: ({ record }) => (
        <SourceIndex index={record.index} start={record.line_start} end={record.line_end} />
      ),
    },
    {
      id: 'identifier',
      label: 'Identificador',
      value: (row) => rowId(row) ?? '',
      render: (row) => <code>{valueLabel(rowId(row))}</code>,
    },
    {
      id: 'status',
      label: 'Situação',
      value: ({ record }) => record.status,
      render: ({ record }) => (
        <span className={`pill ${record.status}`}>{statuses[record.status]}</span>
      ),
    },
    {
      id: 'value',
      label: 'Nome ou valor',
      render: ({ file, record }) => (
        <span className="table-value">
          {valueLabel(record.normalized[file.dataset === 'customers' ? 'name' : 'amount'])}
        </span>
      ),
    },
    {
      id: 'action',
      label: 'Detalhe',
      render: (row) => (
        <button
          type="button"
          className="control detail-button"
          onClick={(event) => onDetail(row, event.currentTarget)}
        >
          Ver detalhe
        </button>
      ),
    },
  ];

  return (
    <section className="panel" aria-labelledby="records-heading">
      <div className="panel-heading">
        <div>
          <h2 id="records-heading">Registros do lote</h2>
          <p>
            {number(rows.length)} de {number(allRows.length)} registros
          </p>
        </div>
      </div>
      <div className="filters">
        <label className="filter search-filter">
          Buscar registros
          <input
            type="search"
            value={filters.query}
            placeholder="Identificador ou valor"
            onChange={(event) => onFilters({ ...filters, query: event.target.value })}
          />
        </label>
        <FileFilter
          value={filters.dataset}
          onChange={(dataset) => onFilters({ ...filters, dataset })}
        />
        <label className="filter">
          Situação
          <select
            value={filters.status}
            onChange={(event) =>
              onFilters({ ...filters, status: event.target.value as RecordFilters['status'] })
            }
          >
            <option value="all">Todas</option>
            <option value="accepted">Aceito</option>
            <option value="rejected">Rejeitado</option>
          </select>
        </label>
      </div>
      <PagedTable
        label="Registros do lote"
        rows={rows}
        columns={columns}
        filters={JSON.stringify(filters)}
        rowKey={({ file, record }) => `${file.dataset}:${record.index}`}
        empty={
          allRows.length
            ? 'Nenhum registro corresponde aos filtros.'
            : 'Nenhum registro neste lote.'
        }
      />
    </section>
  );
}
