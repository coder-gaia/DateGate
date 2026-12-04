import type { DatasetKind, FileSummary, Report, ReportFile, ReportRecord } from './report-data';

export const datasets = { customers: 'Clientes', orders: 'Pedidos' } satisfies Record<
  DatasetKind,
  string
>;

export const statuses = { accepted: 'Aceito', rejected: 'Rejeitado' } as const;
export const severities = { error: 'Erro', warning: 'Aviso' } as const;

const fields: Record<string, string> = {
  customer_id: 'ID do cliente',
  name: 'Nome',
  email: 'Email',
  order_id: 'ID do pedido',
  ordered_at: 'Data do pedido',
  amount: 'Valor',
};

export type RecordRow = { file: ReportFile; record: ReportRecord };

export function fieldLabel(field: string) {
  return Object.hasOwn(fields, field) ? fields[field] : field;
}

export function valueLabel(value: string | null | undefined) {
  if (value == null) return '—';
  if (value === '') return '(vazio)';
  if (!value.trim()) return JSON.stringify(value);
  return value;
}

export function sourceLabel(start: number, end: number) {
  return start === end ? `Linha ${start}` : `Linhas ${start}–${end}`;
}

export function rowId({ file, record }: RecordRow) {
  return record.normalized[file.dataset === 'customers' ? 'customer_id' : 'order_id'];
}

export function totals(report: Report): FileSummary {
  return report.files.reduce(
    (sum, { summary }) => ({
      total: sum.total + summary.total,
      accepted: sum.accepted + summary.accepted,
      rejected: sum.rejected + summary.rejected,
      warnings: sum.warnings + summary.warnings,
    }),
    { total: 0, accepted: 0, rejected: 0, warnings: 0 },
  );
}

export const number = new Intl.NumberFormat('pt-BR').format;
