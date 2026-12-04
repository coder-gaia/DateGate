import { readFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';

test('explora um problema no build estático e volta ao controle pelo teclado', async ({ page }) => {
  const requests: string[] = [];
  page.on('request', (request) => requests.push(request.url()));
  await page.goto('./#problemas');
  await expect(page.getByRole('tab', { name: 'Problemas' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(page.getByLabel('Lote exibido')).toHaveValue('inconsistent');

  await page.getByRole('combobox', { name: /Gravidade/ }).selectOption({ label: 'Aviso' });
  const detail = page.getByRole('button', { name: 'Ver detalhe' });
  await expect(detail).toHaveCount(1);
  await detail.focus();
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('0007');
  await expect(dialog).toContainText(/2\s*(?:[–-]|a)\s*3/);
  await expect(dialog.getByRole('button', { name: 'Fechar detalhe' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  await expect(detail).toBeFocused();

  await page.reload();
  await expect(page.getByRole('tab', { name: 'Problemas' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  expect(requests.every((url) => url.startsWith('http://127.0.0.1:4173/DateGate/'))).toBe(true);
});

test('abre registros a partir do resumo e baixa o relatório do lote selecionado', async ({
  page,
}) => {
  await page.goto('./');
  await page.getByRole('button', { name: 'Ver 11 registros rejeitados' }).click();
  await expect(page.getByRole('tab', { name: 'Registros' })).toHaveAttribute(
    'aria-selected',
    'true',
  );

  await page.getByLabel('Lote exibido').selectOption('valid');
  await page.getByRole('tab', { name: 'Resumo' }).click();
  const reportLink = page.getByRole('link', { name: 'Baixar relatório', exact: true });
  await expect(reportLink).toBeVisible();
  const pendingDownload = page.waitForEvent('download');
  await reportLink.click();
  const download = await pendingDownload;
  expect(download.suggestedFilename()).toBe('report.json');
  const report = JSON.parse(await readFile(await download.path(), 'utf8'));
  expect(
    report.files.map((file: { summary: { rejected: number } }) => file.summary.rejected),
  ).toEqual([0, 0]);
});

test('mantém o filtro e o detalhe acessíveis em uma tela estreita', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('./#problemas');
  await page.getByLabel('Buscar problemas').fill('31/02/2026');
  await page.getByRole('button', { name: 'Ver detalhe' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('31/02/2026');
  await dialog.getByRole('button', { name: 'Fechar detalhe' }).click();
  await expect(dialog).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
});

test('compara as contagens e identifica os arquivos de cada lote', async ({ page }) => {
  await page.goto('./#comparar');
  await expect(page.getByLabel('Lote para comparar')).toHaveValue('valid');
  const counts = page.getByRole('table', { name: 'Comparação de contagens' });
  const rejected = counts.getByRole('row', { name: /Rejeitados/ });
  await expect(rejected.getByRole('cell')).toHaveText(['11', '0', '-11']);
  await expect(page.getByText(/customers\.csv \(SHA-256\)/)).toHaveCount(2);
});

test('sinaliza um relatório com versão de esquema incompatível', async ({ page }) => {
  await page.route('**/reports/batches/*/report.json', async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    await route.fulfill({ response, json: { ...report, schema_version: '2.0.0' } });
  });
  await page.goto('./');
  await expect(page.getByRole('alert')).toContainText('Dados incompatíveis');
});
