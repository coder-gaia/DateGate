import { readFile, stat } from 'node:fs/promises';
import { isManifest, isReport } from '../src/report-data.ts';

const source = new URL('../public/reports/', import.meta.url);

async function readJson(path) {
  return JSON.parse(await readFile(new URL(path, source), 'utf8'));
}

async function verify() {
  const manifest = await readJson('manifest.json');
  if (!isManifest(manifest) || manifest.batches.length === 0) {
    throw new Error('O manifesto da demonstração deve listar pelo menos um lote compatível.');
  }

  for (const batch of manifest.batches) {
    const report = await readJson(batch.report);
    if (!isReport(report) || report.report_id !== batch.report_id) {
      throw new Error(`O relatório do lote ${batch.id} não corresponde ao manifesto e ao esquema.`);
    }

    for (const download of Object.values(batch.downloads)) {
      const file = await stat(new URL(download, source));
      if (!file.isFile() || file.size === 0) {
        throw new Error(`O download ${download} deve apontar para um arquivo preenchido.`);
      }
    }
  }

  console.log(`Relatórios e downloads verificados em ${manifest.batches.length} lotes.`);
}

try {
  await verify();
} catch (error) {
  console.error(error.message);
  console.error(
    'Na raiz, regenere os arquivos com uv run --locked dategate demo --output web/public/reports',
  );
  process.exitCode = 1;
}
