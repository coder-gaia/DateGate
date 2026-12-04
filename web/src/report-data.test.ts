import { afterEach, describe, expect, it, vi } from 'vitest';
import reportFixture from '../../shared/fixtures/report.v1.json' with { type: 'json' };
import {
  isManifest,
  isReport,
  loadManifest,
  loadReport,
  reportAssetUrl,
  type ManifestBatch,
} from './report-data';

function batch(id: string, reportId = reportFixture.report_id): ManifestBatch {
  const directory = `batches/${reportId}`;
  return {
    id,
    title: 'Lote de demonstração',
    report_id: reportId,
    report: `${directory}/report.json`,
    downloads: {
      customers_accepted: `${directory}/customers.accepted.csv`,
      orders_accepted: `${directory}/orders.accepted.csv`,
      customers_rejected: `${directory}/customers.rejected.csv`,
      orders_rejected: `${directory}/orders.rejected.csv`,
      issues: `${directory}/issues.csv`,
    },
  };
}

function manifest(...batches: ManifestBatch[]) {
  return { schema_version: '1.0.0', batches };
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe('manifest contract', () => {
  const item = batch('valid');

  it('accepts the generated bundle layout and empty catalogs', () => {
    expect(isManifest(manifest(item))).toBe(true);
    expect(isManifest(manifest())).toBe(true);
  });

  it.each([
    'https://example.invalid/report.json',
    '//example.invalid/report.json',
    `/batches/${item.report_id}/report.json`,
    `batches/${item.report_id}/../report.json`,
    `batches/${item.report_id}/%2e%2e/report.json`,
    `${item.report}?other=path`,
    item.report.replaceAll('/', '\\'),
  ])('rejects report paths outside the exact bundle layout (%s)', (report) => {
    expect(isManifest(manifest({ ...item, report }))).toBe(false);
    expect(() => reportAssetUrl(report)).toThrow();
  });

  it('rejects unsupported manifests, duplicate batch IDs, and unrecognized downloads', () => {
    expect(isManifest({ ...manifest(item), schema_version: '2.0.0' })).toBe(false);
    expect(isManifest(manifest(item, item))).toBe(false);
    expect(
      isManifest(manifest({ ...item, downloads: { ...item.downloads, issues: item.report } })),
    ).toBe(false);
    expect(
      isManifest({
        ...manifest(),
        batches: [{ ...item, downloads: { ...item.downloads, extra: 'path' } }],
      }),
    ).toBe(false);
  });
});

describe('report contract', () => {
  it('validates a Python-generated fixture against the versioned schema', () => {
    expect(isReport(reportFixture)).toBe(true);
    expect(isReport({ ...reportFixture, schema_version: '2.0.0' })).toBe(false);
    expect(isReport({ ...reportFixture, engine_version: 1 })).toBe(false);
    expect(
      isReport({
        ...reportFixture,
        issues: [
          {
            ...reportFixture.issues[0],
            location: { ...reportFixture.issues[0].location, record_index: '1' },
          },
        ],
      }),
    ).toBe(false);
  });
});

describe('static data loading', () => {
  it('keeps manifest order and resolves downloads below the deployment base', async () => {
    vi.stubEnv('BASE_URL', '/DateGate/');
    const listed = manifest(batch('inconsistent'), batch('valid', 'b'.repeat(64)));
    const signal = new AbortController().signal;
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(listed)));
    vi.stubGlobal('fetch', fetchMock);

    const loaded = await loadManifest(signal);

    expect(loaded.batches.map((item) => item.id)).toEqual(['inconsistent', 'valid']);
    expect(reportAssetUrl(loaded.batches[0].downloads.issues)).toBe(
      `/DateGate/reports/batches/${reportFixture.report_id}/issues.csv`,
    );
    expect(fetchMock).toHaveBeenCalledWith('/DateGate/reports/manifest.json', {
      headers: { Accept: 'application/json' },
      signal,
    });
  });

  it('checks a loaded report against its manifest identifier', async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockImplementation(async () => new Response(JSON.stringify(reportFixture)));
    vi.stubGlobal('fetch', fetchMock);

    await expect(loadReport(batch('inconsistent'))).resolves.toEqual(reportFixture);
    await expect(loadReport(batch('valid', 'a'.repeat(64)))).rejects.toMatchObject({
      kind: 'incompatible',
    });
  });

  it.each([
    { status: 404, body: '', kind: 'missing' },
    { status: 503, body: '', kind: 'request' },
    { status: 200, body: 'not JSON', kind: 'incompatible' },
    {
      status: 200,
      body: JSON.stringify({ schema_version: '2.0.0', batches: [] }),
      kind: 'incompatible',
    },
  ])('classifies $kind failures when loading the manifest', async ({ status, body, kind }) => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>().mockResolvedValue(new Response(body, { status })));

    await expect(loadManifest()).rejects.toMatchObject({ kind });
  });

  it('reports network failures and preserves intentional cancellations', async () => {
    const controller = new AbortController();
    const networkError = new TypeError('connection interrupted');
    vi.stubGlobal('fetch', vi.fn<typeof fetch>().mockRejectedValue(networkError));

    await expect(loadManifest()).rejects.toMatchObject({ kind: 'request', cause: networkError });

    controller.abort();
    await expect(loadManifest(controller.signal)).rejects.toBe(networkError);
  });
});
