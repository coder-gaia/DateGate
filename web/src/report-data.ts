import Ajv2020 from 'ajv/dist/2020.js';
import reportSchema from '../../shared/schemas/report.v1.schema.json' with { type: 'json' };

const SCHEMA_VERSION = '1.0.0';
const REPORT_FILENAME = 'report.json';
const SHA256 = /^[a-f0-9]{64}$/;
const DOWNLOAD_FILES = {
  customers_accepted: 'customers.accepted.csv',
  orders_accepted: 'orders.accepted.csv',
  customers_rejected: 'customers.rejected.csv',
  orders_rejected: 'orders.rejected.csv',
  issues: 'issues.csv',
};
const ASSET_FILENAMES = new Set([REPORT_FILENAME, ...Object.values(DOWNLOAD_FILES)]);

export type DatasetKind = 'customers' | 'orders';
export type DownloadKind = keyof typeof DOWNLOAD_FILES;
export type DataLoadErrorKind = 'missing' | 'request' | 'incompatible';

export interface Manifest {
  schema_version: typeof SCHEMA_VERSION;
  batches: ManifestBatch[];
}

export interface ManifestBatch {
  id: string;
  title: string;
  report_id: string;
  report: string;
  downloads: Record<DownloadKind, string>;
}

export interface SourceLocation {
  dataset: DatasetKind;
  record_index: number;
  line_start: number;
  line_end: number;
}

export interface Issue {
  code: string;
  severity: 'error' | 'warning';
  location: SourceLocation;
  field: string;
  source_column: string | null;
  original_value: string | null;
  message: string;
  related: SourceLocation[];
}

export interface ReportTransformation {
  rule: string;
  field: string;
  before: string | null;
  after: string | null;
}

export interface ReportRecord {
  index: number;
  line_start: number;
  line_end: number;
  status: 'accepted' | 'rejected';
  original: Record<string, string>;
  normalized: Record<string, string | null>;
  transformations: ReportTransformation[];
}

export interface FileSummary {
  total: number;
  accepted: number;
  rejected: number;
  warnings: number;
}

export interface ReportFile {
  dataset: DatasetKind;
  filename: string;
  sha256: string;
  headers: string[];
  extra_headers: string[];
  summary: FileSummary;
  records: ReportRecord[];
}

export interface Report {
  schema_version: typeof SCHEMA_VERSION;
  engine_version: string;
  rules_version: string;
  configuration_sha256: string;
  report_id: string;
  currency: string;
  files: [ReportFile, ReportFile];
  issues: Issue[];
}

export class DataLoadError extends Error {
  readonly kind: DataLoadErrorKind;

  constructor(kind: DataLoadErrorKind, message: string, options?: ErrorOptions) {
    super(message, options);
    this.kind = kind;
    this.name = 'DataLoadError';
  }
}

const validateReport = new Ajv2020().compile<Report>(reportSchema);

export async function loadManifest(signal?: AbortSignal): Promise<Manifest> {
  const data = await fetchJson(reportsUrl('manifest.json'), 'manifesto de lotes', signal);
  if (!isManifest(data)) {
    throw new DataLoadError('incompatible', 'O manifesto de lotes tem um formato incompatível.');
  }
  return data;
}

export async function loadReport(batch: ManifestBatch, signal?: AbortSignal): Promise<Report> {
  const data = await fetchJson(reportAssetUrl(batch.report), 'relatório do lote', signal);
  if (!isReport(data)) {
    throw new DataLoadError('incompatible', 'O relatório tem um formato incompatível.');
  }
  if (data.report_id !== batch.report_id) {
    throw new DataLoadError(
      'incompatible',
      'O identificador do relatório difere do lote selecionado.',
    );
  }
  return data;
}

export function isReport(value: unknown): value is Report {
  return validateReport(value) && value.files[0].dataset !== value.files[1].dataset;
}

export function reportAssetUrl(path: string): string {
  const parts = path.split('/');
  const [folder, reportId, filename] = parts;
  if (
    parts.length !== 3 ||
    folder !== 'batches' ||
    !SHA256.test(reportId) ||
    !ASSET_FILENAMES.has(filename)
  ) {
    throw new DataLoadError(
      'incompatible',
      'O caminho do arquivo está fora do lote da demonstração.',
    );
  }
  return reportsUrl(path);
}

function reportsUrl(path: string): string {
  return `${import.meta.env.BASE_URL}reports/${path}`;
}

async function fetchJson(url: string, resource: string, signal?: AbortSignal): Promise<unknown> {
  let response: Response;
  try {
    response = await fetch(url, { headers: { Accept: 'application/json' }, signal });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw requestError(resource, error);
  }
  if (response.status === 404 || response.status === 410) {
    throw new DataLoadError('missing', `O ${resource} está indisponível.`);
  }
  if (!response.ok) throw requestError(resource);

  let body: string;
  try {
    body = await response.text();
  } catch (error) {
    if (signal?.aborted) throw error;
    throw requestError(resource, error);
  }
  try {
    const data: unknown = JSON.parse(body);
    return data;
  } catch (error) {
    throw new DataLoadError('incompatible', `O ${resource} não contém JSON válido.`, {
      cause: error,
    });
  }
}

function requestError(resource: string, cause?: unknown): DataLoadError {
  return new DataLoadError('request', `Falha ao carregar o ${resource}.`, { cause });
}

export function isManifest(value: unknown): value is Manifest {
  if (
    !isObject(value) ||
    value.schema_version !== SCHEMA_VERSION ||
    !Array.isArray(value.batches)
  ) {
    return false;
  }
  const batches: unknown[] = value.batches;
  if (!batches.every(isManifestBatch)) return false;
  return new Set(batches.map((batch) => batch.id)).size === batches.length;
}

function isManifestBatch(value: unknown): value is ManifestBatch {
  if (
    !isObject(value) ||
    typeof value.id !== 'string' ||
    !value.id.trim() ||
    typeof value.title !== 'string' ||
    !value.title.trim() ||
    typeof value.report_id !== 'string' ||
    !SHA256.test(value.report_id) ||
    !isObject(value.downloads)
  ) {
    return false;
  }
  const directory = `batches/${value.report_id}`;
  const downloads = value.downloads;
  const expectedDownloads = Object.entries(DOWNLOAD_FILES);
  return (
    value.report === `${directory}/${REPORT_FILENAME}` &&
    Object.keys(downloads).length === expectedDownloads.length &&
    expectedDownloads.every(([kind, filename]) => downloads[kind] === `${directory}/${filename}`)
  );
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
