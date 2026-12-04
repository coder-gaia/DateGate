import { useEffect, useState } from 'react';
import { DataLoadError, loadReport, type ManifestBatch, type Report } from './report-data';

export type LoadState<T> =
  | { kind: 'loading' }
  | { kind: 'ready'; data: T }
  | { kind: 'missing' | 'incompatible' | 'request' };

export function failure(error: unknown): LoadState<never> {
  return { kind: error instanceof DataLoadError ? error.kind : 'request' };
}

export function useReport(batch: ManifestBatch | undefined) {
  const [revision, setRevision] = useState(0);
  const [loaded, setLoaded] = useState<{
    batch: ManifestBatch;
    revision: number;
    state: LoadState<Report>;
  }>();

  useEffect(() => {
    if (!batch) return;
    const controller = new AbortController();
    const finish = (state: LoadState<Report>) => {
      if (!controller.signal.aborted) setLoaded({ batch, revision, state });
    };
    void loadReport(batch, controller.signal).then(
      (data) => finish({ kind: 'ready', data }),
      (error: unknown) => finish(failure(error)),
    );
    return () => controller.abort();
  }, [batch, revision]);

  const state: LoadState<Report> =
    loaded && loaded.batch === batch && loaded.revision === revision
      ? loaded.state
      : { kind: 'loading' };
  return { state, retry: () => setRevision((value) => value + 1) };
}
