// Every build pack in packs/: run make pack first. No page may log an error, break its Content-Security-Policy or ask another computer for anything.
// SHOTS=<folder> also writes pictures of the pages there.
import { spawn, type ChildProcess } from 'node:child_process';
import { existsSync, globSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { expect, test as base, type Page } from '@playwright/test';

const repo = resolve(import.meta.dirname, '../..'), folder = join(repo, 'packs');
const packs = globSync('*/pack.json', { cwd: folder }).map(dirname).sort();
if (!packs.length) throw new Error('packs/ is empty: run make pack');

const test = base.extend<{ faults: string[] }, { home: string }>({
  home: [async ({}, use) => {
    const child: ChildProcess = spawn('python3', [join(repo, 'tools/serve.py'), '--port', '0', '--quiet'], { stdio: ['ignore', 'pipe', 'inherit'] });
    const url = await new Promise<string>((done, fail) => {
      let out = '';
      child.stdout!.on('data', (chunk: Buffer) => {
        const found = /at (http:\/\/127\.0\.0\.1:\d+)\//.exec(out += chunk);
        if (found) done(found[1]);
      });
      child.on('exit', (code) => fail(new Error(`serve.py stopped with ${code}: ${out}`)));
    });
    await use(`${url}/robot/packs/`);
    child.removeAllListeners('exit').kill('SIGTERM');
  }, { scope: 'worker' }],
  faults: [async ({ page, home }, use) => {
    const faults: string[] = [], own = new URL(home).origin;
    page.on('console', (m) => { if (['error', 'warning'].includes(m.type()) && !/GPU stall|swiftshader/i.test(m.text())) faults.push(`${m.type()}: ${m.text()}`); });
    page.on('pageerror', (error) => faults.push(`exception: ${error.message}`));
    page.on('request', (r) => { if (/^(https?|wss?):/.test(r.url()) && new URL(r.url()).origin !== own) faults.push(`asked ${r.url()}`); });
    page.on('response', (r) => { if (r.status() >= 400) faults.push(`${r.status()} ${r.url()}`); });
    await use(faults);
    expect(faults).toEqual([]);
  }, { auto: true }],
});

const ready = (page: Page) => expect(page.locator('[data-explorer]')).toHaveAttribute('data-state', 'ready');
const visible = (page: Page) => page.evaluate(() => window.oniriPack!.view!.visibleParts.length);

test('the list leads to every pack', async ({ page, home }) => {
  await page.goto(home);
  for (const name of packs) await expect(page.locator(`a[href="${name}/"]`)).toBeVisible();
});

for (const name of packs) test.describe(name, () => {
  test('has its sections, its pictures and its films, and fits the window', async ({ page, home }, info) => {
    await page.goto(`${home}${name}/`);
    const headings = await page.locator('h2').allTextContents();
    for (const heading of ['Key numbers', 'With a load', 'Safety limits', '3D view', 'Parts and cost', 'Weight budget', 'Camera and lidar']) expect(headings).toContain(heading);
    await ready(page);
    for (const picture of await page.locator('img').all()) {
      await picture.scrollIntoViewIfNeeded();
      await expect.poll(() => picture.evaluate((el: HTMLImageElement) => el.complete && el.naturalWidth)).toBeGreaterThan(100);
    }
    for (const film of await page.locator('video').all()) {
      await film.scrollIntoViewIfNeeded();
      await expect.poll(() => film.evaluate((el: HTMLVideoElement) => [el.error?.message ?? '', el.readyState > 0, el.videoWidth])).toEqual(['', true, 800]);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width);
    expect(await page.locator('main').innerText()).not.toMatch(/\bNaN\b|\bnull\b|undefined|\bNone\b|Infinity/);
    if (process.env.SHOTS) {
      await page.evaluate(() => scrollTo(0, 0));
      await page.screenshot({ path: join(process.env.SHOTS, `${name}-${info.project.name}-top.png`) });
      // One picture of the whole page would be longer than the browser can draw
      for (const part of await page.locator('main > section').all()) {
        await part.screenshot({ path: join(process.env.SHOTS, `${name}-${info.project.name}-${await part.getAttribute('aria-labelledby')}.png`) });
      }
    }
  });

  test('the 3D view shows facts, comes apart and switches', async ({ page, home }, info) => {
    await page.goto(`${home}${name}/`);
    await ready(page);
    const view = page.locator('[data-view]');
    await view.scrollIntoViewIfNeeded();
    expect(await visible(page)).toBeGreaterThan(20);
    await page.getByRole('button', { name: 'Side' }).click();
    await page.getByRole('button', { name: 'Dimensions' }).click();
    await expect(page.locator('.dimension').first()).toBeVisible();
    await page.getByRole('button', { name: 'Dimensions' }).click();
    await page.getByLabel('Take apart').fill('80');
    await expect.poll(() => page.evaluate(() => window.oniriPack!.view!.moving)).toBe(false);
    const at = await page.evaluate(() => window.oniriPack!.view!.pointOf('battery'));
    await page.mouse.click(at!.x, at!.y);
    await expect(page.locator('[data-part] h3')).toHaveText('Battery power station');
    await expect(page.locator('[data-part]')).toContainText('Mass');
    const today = page.locator('[data-robot="0"]');
    if (await today.count()) {
      await today.click();
      await expect(today).toHaveAttribute('aria-pressed', 'true');
      await ready(page);
      await expect.poll(() => page.evaluate(() => window.oniriPack!.robot)).toBe(0);
    }
    if (process.env.SHOTS) await page.screenshot({ path: join(process.env.SHOTS, `${name}-${info.project.name}-3d.png`) });
  });

  test('works as a file, without a server', async ({ page }) => {
    const file = join(folder, name, 'index.html');
    expect(existsSync(file)).toBe(true);
    await page.goto(pathToFileURL(file).href);
    await ready(page);
  });
});
