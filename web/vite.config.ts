import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig(({ mode }) => ({
  base: './',
  plugins: [react()],
  publicDir: mode === 'test' ? false : 'public',
  test: { environment: 'jsdom', include: ['src/**/*.test.{ts,tsx}'] },
}));
