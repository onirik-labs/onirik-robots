// The visitor journey through tools/serve.py: landing, robot, drawings, docs and back. No page may log an error, break its
// Content-Security-Policy or ask a host other than 127.0.0.1 for anything. The main site is a separate checkout: without it the
// landing steps are skipped, with a message, and the rest of the journey still runs.
import { spawn, type ChildProcess } from 'node:child_process';
import { existsSync } from 'node:fs';
import { get } from 'node:http';
import { homedir, tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { expect, test as base, type Page } from '@playwright/test';

const repo = resolve(import.meta.dirname, '../..');
const site = (process.env.ONIRIK_SITE_DIR || join(repo, '../site')).replace(/^~(?=\/|$)/, homedir());
const hasSite = existsSync(join(site, 'index.html'));
const hasDocs = existsSync(join(repo, 'docs/dist/index.html'));
if (!hasSite) console.warn(`journey-test: no main site at ${site} (set ONIRIK_SITE_DIR). The landing steps are skipped.`);

interface Running { url: string; port: number; stop(): Promise<void> }

/** tools/serve.py on a port that the system picks. It is our own child process: stopping it stops nothing else. */
async function serve(...args: string[]): Promise<Running> {
  const child: ChildProcess = spawn('python3', [join(repo, 'tools/serve.py'), '--port', '0', '--quiet', ...args], { stdio: ['ignore', 'pipe', 'pipe'] });
  const url = await new Promise<string>((done, fail) => {
    let out = '';
    child.stdout!.on('data', (chunk: Buffer) => {
      out += chunk;
      const found = /Serving the journey at (http:\/\/127\.0\.0\.1:\d+)\//.exec(out);
      if (found) done(found[1]);
    });
    child.on('exit', (code) => fail(new Error(`serve.py stopped with ${code}: ${out}`)));
  });
  const port = Number(new URL(url).port);
  expect(port, 'the test must never use the port of make serve').not.toBe(8140);
  return { url, port, stop: () => new Promise((done) => { child.removeAllListeners('exit'); child.once('exit', () => done()); child.kill('SIGTERM'); }) };
}

const test = base.extend<{ faults: string[] }, { journey: Running }>({
  journey: [async ({}, use) => {
    const running = await serve('--site', site);
    await use(running);
    await running.stop();
  }, { scope: 'worker' }],
  baseURL: async ({ journey }, use) => use(journey.url),
  /** What went wrong so far. A test that expects a fault removes it: faults.splice(0). */
  faults: [async ({ page }, use) => {
    const faults: string[] = [];
    page.on('console', (message) => { if (message.type() === 'error') faults.push(`console: ${message.text()} (${message.location().url})`); });
    page.on('pageerror', (error) => {
      // On a busy computer the next page can be on the screen before Chromium is ready to fade. It then opens without the fade and reports this. The test of the
      // fade below still fails if it never works.
      if (error.message === 'Transition was aborted because of invalid state. Page already revealed') return;
      faults.push(`script: ${error.message} (${page.url()})`);
    });
    page.on('request', (request) => {
      const { protocol, hostname } = new URL(request.url());
      if (protocol !== 'data:' && protocol !== 'blob:' && hostname !== '127.0.0.1') faults.push(`request left 127.0.0.1: ${request.url()}`);
    });
    await page.exposeFunction('reportViolation', (text: string) => void faults.push(`policy: ${text}`));
    await page.addInitScript(() => document.addEventListener('securitypolicyviolation', (e) => {
      (window as unknown as { reportViolation(text: string): void }).reportViolation(`${e.violatedDirective} blocked ${e.blockedURI} ${e.sourceFile ?? ''}`);
    }));
    await use(faults);
    expect(faults).toEqual([]);
  }, { auto: true }],
});

interface Explorer extends HTMLElement { robotView: { selected: string | null } }

const explorerReady = (page: Page) => expect(page.locator('[data-explorer]')).toHaveAttribute('data-state', 'ready', { timeout: 90_000 });

/** The path of a request as the browser would send it, with no tidying: Playwright's own client would remove a "..". */
const raw = (running: Running, path: string) => new Promise<{ status: number; type: string; body: string }>((done, fail) => {
  get({ host: '127.0.0.1', port: running.port, path }, (response) => {
    let body = '';
    response.on('data', (chunk) => { body += chunk; });
    response.on('end', () => done({ status: response.statusCode!, type: String(response.headers['content-type']), body }));
  }).on('error', fail);
});

test.beforeEach(() => {
  expect(hasDocs, 'docs/dist is missing: run make docs').toBe(true);
});

test('landing, robot, drawings, docs and back to the landing', async ({ page, journey }) => {
  test.info().annotations.push({ type: 'main site', description: hasSite ? site : `skipped: no checkout at ${site}` });

  if (hasSite) {
    await test.step('landing, with the film and the waitlist, and the robot one click away', async () => {
      await page.goto('/');
      await expect(page.getByRole('heading', { level: 1 })).toHaveText('Give your AI agent a body in the real world.');
      await expect(page.getByRole('link', { name: 'Join the waitlist' }).first()).toBeVisible();
      const film = page.locator('video');
      await expect(film).toBeInViewport({ ratio: 0.9 });
      await expect.poll(() => film.evaluate((v: HTMLVideoElement) => !v.paused && v.currentTime > 0), { timeout: 30_000 }).toBe(true);
      // There is no button (owner, 2026-12-22): a click or a key on the film stops it and starts it again
      const paused = () => film.evaluate((v: HTMLVideoElement) => v.paused);
      await film.click();
      expect(await paused()).toBe(true);
      await film.press('Enter');
      await expect.poll(paused).toBe(false);
    });

    await test.step('the robot in four scenes: a button leads to each, with its own text, picture and names', async () => {
      // The second button of the first screen leads to the simulation (owner, 2026-12-23); a visitor comes to the four scenes by scrolling
      await expect(page.getByRole('link', { name: 'Try the simulation' })).toHaveAttribute('href', '/robot/simulate/');
      await page.getByRole('heading', { name: 'One open base. Many modules.' }).scrollIntoViewIfNeeded();
      await expect(page.getByRole('heading', { name: 'One open base. Many modules.' })).toBeInViewport();
      const scenes = page.getByRole('navigation', { name: 'The robot in four scenes' });
      for (const [i, name] of ['Robot', 'Agent', 'Navigation', 'Customizable'].entries()) {
        await scenes.getByRole('link', { name }).click();
        await expect(page.locator('.steps li').nth(i)).toBeInViewport({ ratio: 0.5 });
        await expect(page.locator('.notes.on')).toHaveAttribute('data-scene', String(i + 1)); // the names appear when the picture has arrived
        await expect(scenes.locator('[aria-current]')).toHaveText(name);
      }
      await expect(page.locator('#scene')).toHaveClass(/live/); // the canvas shows a picture of the robot
      await page.getByRole('link', { name: 'Turn it in 3D' }).click();
    });
  } else {
    await page.goto('/robot/?config=v0');
  }

  const robotNav = page.getByRole('navigation', { name: 'Robot' });
  await test.step('robot page, and on to the drawings', async () => {
    await expect(page).toHaveURL(/\/robot\/\?config=v0$/);
    await explorerReady(page);
    await robotNav.getByRole('link', { name: 'Drawings' }).click();
  });

  await test.step('drawings, same configuration, tap a part, in Spanish', async () => {
    await expect(page).toHaveURL(/\/robot\/drawings\/\?config=v0$/);
    await page.getByRole('navigation', { name: 'Sheets' }).getByRole('link', { name: /where the plates are welded/ }).click();
    const wheel = page.locator('#stage[data-shows="welded-plates"] [data-part="wheel_right"] circle').first();
    await wheel.scrollIntoViewIfNeeded();
    const { x, y, width, height } = (await wheel.boundingBox())!;
    await page.mouse.click(x + width / 2, y + height - 4); // below the motor plate
    await expect(page).toHaveURL(/config=v0&.*part=wheel_right$/);
    await page.getByRole('link', { name: 'Español', exact: true }).click();
    await expect(page).toHaveURL(/lang=es/);
    await robotNav.getByRole('link', { name: 'Vista 3D' }).click();
  });

  await test.step('robot page again, same part and configuration', async () => {
    await expect(page).toHaveURL(/\/robot\/\?(?=.*config=v0)(?=.*part=wheel_right)(?=.*lang=es)/);
    await explorerReady(page);
    expect(await page.locator('[data-explorer]').evaluate((e) => (e as Explorer).robotView.selected)).toBe('wheel_right');
  });

  await test.step('docs page', async () => {
    await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Docs' }).click();
    await expect(page).toHaveURL(/\/robot\/start-here\/today\/\?config=v0$/);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  });

  if (hasSite) {
    await test.step('back to the landing, through the robot page and straight from the docs', async () => {
      await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Robot' }).click();
      await expect(page).toHaveURL(/\/robot\/$/); // a documentation page does not keep the configuration
      const home = page.getByRole('link', { name: 'Onirik Labs, home' });
      await home.click();
      await expect(page).toHaveURL(`${journey.url}/`);
      await expect(page.getByRole('link', { name: 'Try the simulation' })).toBeVisible();
      await page.goBack();
      await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Docs' }).click();
      await home.click();
      await expect(page).toHaveURL(`${journey.url}/`);
    });
  }
});

test('the old address of the products page leads to the robot on the landing page', async ({ page, journey }) => {
  test.skip(!hasSite, `no main site at ${site}`);
  for (const path of ['/products/', '/products']) {
    await page.goto(path);
    await expect(page, path).toHaveURL(`${journey.url}/#robot`);
    await expect(page.locator('#robot').getByRole('heading', { name: 'One open base. Many modules.' })).toBeInViewport();
  }
});

// The bar is written twice: by hand in index.html of the main site, and in src/components/SiteBar.astro here
for (const { width, height } of [{ width: 1440, height: 900 }, { width: 820, height: 1180 }, { width: 390, height: 844 }]) {
  test(`the bar is the same on every page at ${width} x ${height}`, async ({ page }) => {
    test.skip(!hasSite, `no main site at ${site}: nothing to compare with`);
    await page.setViewportSize({ width, height });
    const bar = async (path: string) => {
      await page.goto(path);
      await page.evaluate(() => document.fonts.ready.then(() => 0));
      await expect(page.getByRole('navigation', { name: 'Main' }).getByRole('link')).toHaveCount(width < 448 ? 4 : 5); // on a phone Contact is in the footer
      return page.evaluate(() => {
        const nav = document.querySelector('nav[aria-label=Main]')!, parts = [document.querySelector('[aria-label="Onirik Labs, home"] svg')!, ...nav.querySelectorAll('a')];
        return parts.map((e) => {
          const { x, y, width, height } = e.getBoundingClientRect(), link = e.closest('a')!, { fontFamily, fontSize, fontWeight } = getComputedStyle(link);
          // Both are Barlow. The widths below show that it is the same font
          return { label: link.textContent!.trim(), target: new URL(link.href).href.replace(/\?.*/, ''), font: [/^"?Barlow"?,/.test(fontFamily), fontSize, fontWeight], box: { x, y, width, height } };
        });
      });
    };
    const landing = await bar('/');
    expect(landing.map((l) => l.label)).toEqual(['', 'Robot', 'Simulate', 'Docs', 'Blog', 'Contact']);
    for (const path of ['/blog/', '/robot/', '/robot/drawings/', '/robot/simulate/', '/robot/reference/specs/', '/robot/start-here/today/']) {
      const here = await bar(path);
      expect(here.map(({ label, target, font }) => ({ label, target, font })), path).toEqual(landing.map(({ label, target, font }) => ({ label, target, font })));
      for (const [i, { label, box }] of here.entries()) {
        for (const side of ['x', 'y', 'width', 'height'] as const) {
          expect(Math.abs(box[side] - landing[i].box[side]), `${label || 'the wordmark'} on ${path}: ${side} is ${box[side]}, and ${landing[i].box[side]} on the landing`).toBeLessThanOrEqual(2);
        }
      }
    }
  });
}

// A hard cut, never a fade (owner, 2026-12-14): no page asks the browser for a view transition
test('one page follows the next without a fade, whatever motion a visitor prefers', async ({ page }) => {
  await page.addInitScript(() => addEventListener('pagereveal', (event) => {
    const change = (event as Event & { viewTransition: { ready: Promise<void> } | null }).viewTransition;
    void (async () => { document.documentElement.dataset.change = change ? await change.ready.then(() => 'fade', (error) => String(error)) : 'none'; })();
  }));
  for (const reducedMotion of ['no-preference', 'reduce'] as const) {
    await page.emulateMedia({ reducedMotion });
    await page.goto(hasSite ? '/' : '/robot/reference/specs/');
    for (const name of ['Robot', 'Drawings', '3D view', 'Docs', 'Simulate', ...(hasSite ? ['Onirik Labs, home'] : [])]) {
      const area = name === 'Robot' ? page.getByRole('navigation', { name: 'Main' }) : page; // the landing has a second "Robot": the button of a scene
      await area.getByRole('link', { name, exact: true }).click();
      await expect(page.locator('html'), `to ${name}`).toHaveAttribute('data-change', 'none');
    }
  }
});

test('the files of the main site that are not for the public give 404', async ({ journey }) => {
  const robot = ['/robot/_headers', '/robot/../demo.html', '/robot/%2e%2e/demo.html', '/robot/..%2f..%2fetc/passwd'];
  const main = [
    '/demo.html', '/stealth.html', '/story.html', '/particles.html', '/_headers', '/_headers.demo', '/_redirects', '/products/index.html', '/README.md', '/404.html',
    '/.git/config', '/.git/HEAD', '/scripts/check-csp.py', '/scripts/sync-robot.py', '/.github/workflows/deploy.yml',
    '/%2e%2e/%2e%2e/etc/passwd',
  ];
  if (!hasSite) console.warn(`journey-test: no main site at ${site}: its blocked files are not checked`);
  const blocked = hasSite ? [...main, ...robot] : robot;
  for (const path of blocked) {
    const { status, body } = await raw(journey, path);
    expect(status, path).toBe(404);
    expect(body, path).not.toMatch(/root:|<title>[^<]*(demo|stealth)/i);
  }
  const { status, type } = await raw(journey, '/robot/files/robot.glb');
  expect([status, type]).toEqual([200, 'model/gltf-binary']);
});

test('with /robot/ missing the landing still loads', async ({ page, faults }) => {
  test.skip(!hasSite, `no main site at ${site}: the landing cannot load without it`);
  const running = await serve('--site', site, '--docs', join(tmpdir(), 'journey-test-no-docs'));
  try {
    await page.goto(`${running.url}/`);
    await expect(page.getByRole('link', { name: 'Try the simulation' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'One open base. Many modules.' })).toBeAttached();
    expect(faults).toEqual([]);
    const response = await page.goto(`${running.url}/robot/`);
    expect(response!.status()).toBe(503);
    await expect(page.getByText('make docs')).toBeVisible();
    expect(faults).toEqual([expect.stringContaining('status of 503')]); // the browser logs the status of the page itself: expected here
    faults.splice(0);
  } finally {
    await running.stop();
  }
});

test('with the main site missing the robot pages still load', async ({ page, faults }) => {
  const running = await serve('--site', join(tmpdir(), 'journey-test-no-site'));
  try {
    await page.goto(`${running.url}/robot/?config=v0`);
    await explorerReady(page);
    const response = await page.goto(`${running.url}/`);
    expect(response!.status()).toBe(503);
    await expect(page.getByText('--site')).toBeVisible();
    expect(faults).toEqual([expect.stringContaining('status of 503')]);
    faults.splice(0);
  } finally {
    await running.stop();
  }
});
