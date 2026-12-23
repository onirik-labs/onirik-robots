// make journey-test: the whole visitor journey through tools/serve.py, in headless Chromium without a GPU.
// The server is started by the spec itself, on a free port that the system picks, never 8140.
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: '.',
  testMatch: '*.spec.ts',
  forbidOnly: !!process.env.CI,
  workers: 1,
  // The 3D view is drawn without a GPU. On a busy computer that browser draws about one picture a second, so a smooth scroll alone takes up to 8 s (measured 2026-12-22)
  timeout: 300_000,
  expect: { timeout: 30_000 },
  reporter: 'list',
  use: {
    browserName: 'chromium',
    viewport: { width: 1440, height: 900 },
    launchOptions: { args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] },
  },
});
