import { defineConfig } from '@playwright/test';

const baseURL = 'http://127.0.0.1:4173/DateGate/';

export default defineConfig({
  testDir: './e2e',
  use: { baseURL, browserName: 'chromium', trace: 'retain-on-failure' },
  webServer: {
    command: 'npm run preview -- --host 127.0.0.1 --port 4173 --strictPort --base /DateGate/',
    url: baseURL,
    reuseExistingServer: false,
  },
});
