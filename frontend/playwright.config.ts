import { defineConfig } from '@playwright/test'

const py = process.env.IRA_PYTHON ?? 'python'

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  reporter: [['list']],
  use: {
    baseURL: 'http://localhost:4173',
    // Cloud container has Google Chrome installed; set PW_CHANNEL=chromium to use Playwright's own build.
    channel: process.env.PW_CHANNEL ?? 'chrome',
  },
  webServer: [
    {
      // Real backend against the database in DATABASE_URL (default postgres://ira:ira@localhost:5432/ira).
      command: `${py} manage.py migrate --noinput && ${py} manage.py import_corpus tests/fixtures/corpus_sample.jsonl --name e2e-sample && ${py} manage.py runserver 127.0.0.1:8000 --noreload`,
      cwd: '../backend',
      url: 'http://127.0.0.1:8000/health/ready',
      // OpenAlex is pointed at a closed port unless IRA_E2E_OPENALEX=live, so CI never spends budget and the
      // provider-error path is exercised for real.
      env: { DJANGO_DEBUG: '1', IRA_AUTH_THROTTLE: '1000/min', OPENALEX_BASE_URL: process.env.IRA_E2E_OPENALEX === 'live' ? '' : 'http://127.0.0.1:9', NO_PROXY: '127.0.0.1,localhost', no_proxy: '127.0.0.1,localhost' },
      reuseExistingServer: true,
      timeout: 120_000,
    },
    { command: 'npm run build && npx vite preview --port 4173 --strictPort', port: 4173, reuseExistingServer: true, timeout: 120_000 },
  ],
})
