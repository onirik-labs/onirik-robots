// make docs-test: the built site, at /robot/ and with its own headers, in headless Chromium without a GPU.
import { createServer, type AddressInfo } from 'node:net';
import { defineConfig } from '@playwright/test';

// Free ports, so that two checkouts can test at the same time. The workers read this file again and inherit them
const free = () => new Promise<string>((resolve) => {
  const probe = createServer().listen(0, '127.0.0.1', () => {
    const { port } = probe.address() as AddressInfo;
    probe.close(() => resolve(String(port)));
  });
});
process.env.PORT ??= await free();
process.env.EXAMPLE_PORT ??= await free();
const site = (port = '') => `http://127.0.0.1:${port}/robot/`;
// The site with two example modules (make docs-test builds it), because the robot has no module that can be selected yet
const example = { testMatch: 'modules.spec.ts' }, real = { testIgnore: 'modules.spec.ts' };
const desktop = { viewport: { width: 1440, height: 900 } }, phone = { viewport: { width: 390, height: 844 }, hasTouch: true };

export default defineConfig({
  testDir: 'tests',
  testMatch: '*.spec.ts',
  forbidOnly: !!process.env.CI,
  workers: 2,
  // These only end a test that hangs. Without a graphics card the browser can hold back a frame for more than ten seconds when the machine is busy,
  // and then a page that does the right thing does it late
  timeout: 90_000,
  expect: { timeout: 30_000 },
  reporter: 'list',
  use: {
    baseURL: site(process.env.PORT),
    browserName: 'chromium',
    launchOptions: { args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] },
  },
  projects: [
    { name: 'desktop', ...real, use: desktop },
    { name: 'phone', ...real, use: phone },
    { name: 'modules, desktop', ...example, use: { ...desktop, baseURL: site(process.env.EXAMPLE_PORT) } },
    { name: 'modules, phone', ...example, use: { ...phone, baseURL: site(process.env.EXAMPLE_PORT) } },
  ],
  webServer: [['.', process.env.PORT], ['../.example-site/docs', process.env.EXAMPLE_PORT]].map(([docs, port]) => (
    { command: `exec node ${docs}/scripts/serve.mjs ${port}`, url: site(port), reuseExistingServer: false })),
});
