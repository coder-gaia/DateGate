import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';
import { App } from './App';

afterEach(cleanup);

it('mostra que a demonstração ainda não tem lotes para explorar', () => {
  render(<App />);

  expect(screen.getByRole('heading', { level: 1, name: 'Relatórios de validação' })).toBeTruthy();
  expect(screen.getByRole('region', { name: 'Nenhum lote disponível' })).toBeTruthy();
  expect(screen.queryByRole('table')).toBeNull();
});
