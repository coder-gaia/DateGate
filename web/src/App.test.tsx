import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import reportFixture from '../../shared/fixtures/report.v1.json' with { type: 'json' };
import { App } from './App';
import { isReport, type ManifestBatch, type Report } from './report-data';

function fixture(): Report {
  const value: unknown = structuredClone(reportFixture);
  if (!isReport(value)) throw new Error('O fixture deve seguir o esquema do relatório.');
  return value;
}

function batch(id: string, title: string, report: Report): ManifestBatch {
  const path = `batches/${report.report_id}`;
  return {
    id,
    title,
    report_id: report.report_id,
    report: `${path}/report.json`,
    downloads: {
      customers_accepted: `${path}/customers.accepted.csv`,
      orders_accepted: `${path}/orders.accepted.csv`,
      customers_rejected: `${path}/customers.rejected.csv`,
      orders_rejected: `${path}/orders.rejected.csv`,
      issues: `${path}/issues.csv`,
    },
  };
}

function serve(batches: ManifestBatch[], reports: Map<string, unknown> = new Map()) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string) => {
      if (input.endsWith('/manifest.json'))
        return Response.json({ schema_version: '1.0.0', batches });
      const report = reports.get(input.split('/').at(-2) ?? '');
      return report ? Response.json(report) : new Response(null, { status: 404 });
    }),
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, '', '/');
});

it('indica que a demonstração não tem lotes para explorar', async () => {
  serve([]);
  render(<App />);

  expect(screen.getByRole('heading', { level: 1, name: 'Relatórios de validação' })).toBeTruthy();
  expect(await screen.findByRole('region', { name: 'Nenhum lote disponível' })).toBeTruthy();
  expect(screen.queryByRole('table')).toBeNull();
});

it('abre avisos pelo resumo e permite filtrar, ordenar e inspecionar a origem', async () => {
  const report = fixture();
  serve([batch('valid', 'Lote válido', report)], new Map([[report.report_id, report]]));
  render(<App />);

  fireEvent.click(await screen.findByRole('button', { name: 'Ver 1 aviso' }));
  expect((screen.getByLabelText('Gravidade') as HTMLSelectElement).value).toBe('warning');
  expect(screen.getByText('1 de 1 problemas')).toBeTruthy();

  const search = screen.getByRole('searchbox', { name: 'Buscar problemas' });
  fireEvent.change(search, { target: { value: 'identificador_inexistente' } });
  expect(screen.getByText('Nenhum problema corresponde aos filtros.')).toBeTruthy();
  fireEvent.change(search, { target: { value: 'espacos' } });
  expect(screen.getByText('identifier_whitespace_normalized')).toBeTruthy();

  const sort = screen.getByRole('button', { name: 'Ordenar por Gravidade' });
  fireEvent.click(sort);
  expect(sort.closest('th')?.getAttribute('aria-sort')).toBe('ascending');
  fireEvent.click(sort);
  expect(sort.closest('th')?.getAttribute('aria-sort')).toBe('descending');

  const detail = screen.getByRole('button', { name: 'Ver detalhe' });
  fireEvent.click(detail);
  const dialog = screen.getByRole('dialog', { name: 'Detalhe do problema' });
  expect(within(dialog).getByText('Registro 1 · Linhas 2–3')).toBeTruthy();
  expect(within(dialog).getByRole('heading', { name: 'Valor original' })).toBeTruthy();
  expect(within(dialog).getByRole('heading', { name: 'Valor normalizado' })).toBeTruthy();
  fireEvent.click(within(dialog).getByRole('button', { name: 'Ver registro completo' }));
  const record = screen.getByRole('dialog', { name: 'Detalhe do registro' });
  fireEvent.click(
    within(record).getByRole('button', { name: /espaços externos foram removidos/i }),
  );
  const issue = screen.getByRole('dialog', { name: 'Detalhe do problema' });
  fireEvent.click(within(issue).getByRole('button', { name: 'Fechar detalhe' }));
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(document.activeElement).toBe(detail);
});

it('compara dois relatórios e mantém o download associado ao lote selecionado', async () => {
  const valid = fixture();
  const inconsistent = { ...fixture(), report_id: 'f'.repeat(64), rules_version: 'demo.v2' };
  const batches = [
    batch('valid', 'Lote válido', valid),
    batch('inconsistent', 'Lote com inconsistências', inconsistent),
  ];
  serve(
    batches,
    new Map([
      [valid.report_id, valid],
      [inconsistent.report_id, inconsistent],
    ]),
  );
  render(<App />);

  const download = await screen.findByRole('link', { name: 'Baixar relatório' });
  expect(download.getAttribute('href')).toContain(inconsistent.report_id);
  fireEvent.click(screen.getByRole('tab', { name: 'Comparar lotes' }));
  expect(await screen.findByRole('table', { name: 'Comparação de contagens' })).toBeTruthy();
  expect(screen.getByText('demo.v2')).toBeTruthy();

  fireEvent.change(screen.getByLabelText('Lote exibido'), { target: { value: 'valid' } });
  expect(
    (await screen.findByRole('link', { name: 'Baixar relatório' })).getAttribute('href'),
  ).toContain(valid.report_id);
});

it('explica quando o relatório é incompatível e não mostra indicadores', async () => {
  const report = fixture();
  serve(
    [batch('valid', 'Lote válido', report)],
    new Map([[report.report_id, { ...report, schema_version: '2.0.0' }]]),
  );
  render(<App />);

  expect(await screen.findByRole('alert')).toBeTruthy();
  expect(screen.getByRole('heading', { name: 'Dados incompatíveis' })).toBeTruthy();
  expect(screen.queryByRole('table')).toBeNull();
  expect(screen.queryByRole('link', { name: 'Baixar relatório' })).toBeNull();
});
