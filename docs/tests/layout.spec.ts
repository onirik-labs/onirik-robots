// What every page shares: the shell, the navigation, the configuration in the URL, and what the site must never do.
import { spawn } from 'node:child_process';
import { globSync, readFileSync } from 'node:fs';
import { createInterface } from 'node:readline';
import { join } from 'node:path';
import type { Page } from '@playwright/test';
import configs from '../src/data/configs.json' with { type: 'json' };
import { expect, openGroups, test } from './site.ts';

const docs = join(import.meta.dirname, '..');
const pages = globSync('dist/**/*.html', { cwd: docs }).map((file) => file.slice('dist/'.length).replace(/index\.html$/, '')).sort();
const shells = ['', 'drawings/', 'simulate/'];

test('every page opens without an error, a policy violation or an external request', async ({ page, faults }) => {
  test.slow(); // about forty pages, one after another
  expect(pages).toEqual(expect.arrayContaining([...shells, 'reference/specs/', 'api/onirik_api/']));
  for (const path of pages) {
    const response = await page.goto(path, { waitUntil: 'networkidle' });
    expect(response!.headers()['content-security-policy'], path).toContain("default-src 'none'");
  }
  expect(faults).toEqual([]);
});

test('every link to our own pages and files works', async ({ page, request }) => {
  const links = new Set<string>();
  for (const path of pages.filter((p) => !p.startsWith('api/'))) {
    await page.goto(path);
    for (const href of await page.locator('a[href], link[href], img[src]').evaluateAll((all) => all.map((e) => (e as HTMLAnchorElement).href || (e as HTMLImageElement).src))) {
      const url = new URL(href);
      if (url.origin === new URL(page.url()).origin) links.add(url.pathname);
    }
  }
  const outside = [...links].filter((path) => !path.startsWith('/robot/')).sort();
  expect(outside).toEqual(['/', '/blog/', '/ovidian/']); // the other repository serves them
  for (const path of links) if (!outside.includes(path)) expect((await request.get(path)).status(), path).toBe(200);
});

for (const path of shells) {
  test(`the shell of /robot/${path} has its landmarks, fits the window and marks its own page`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole('banner')).toBeVisible();
    await expect(page.getByRole('contentinfo')).toHaveText(/Onirik V0 is an open robot by Onirik Labs\.\s*Hardware specs/);
    await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1);
    const nav = page.getByRole('navigation', { name: 'Main' });
    await expect(nav.locator('a')).toHaveText(['Robot', 'Simulate', 'Docs', 'Blog', 'Contact']);
    await expect(page.getByRole('banner').getByRole('link', { name: 'Onirik Labs, home' })).toHaveAttribute('href', '/');
    // The drawings are a page about the robot, so there the menu marks "Robot"
    const [mark, marked] = path === 'drawings/' ? ['true', ''] : ['page', path];
    await expect(nav.locator(`[aria-current=${mark}]`)).toHaveAttribute('href', new RegExp(`^/robot/${marked}(\\?|$)`));
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
    await page.keyboard.press('Tab');
    await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('main')).toBeFocused();
  });
}

test('on a phone every link and button is high enough for a finger', async ({ page }, { project }) => {
  test.skip(project.name !== 'phone', 'a mouse is more precise');
  for (const path of ['?part=wheel_left', 'drawings/?part=battery', 'drawings/?lang=es&sheet=wheel-bracket', 'simulate/']) {
    await page.goto(path);
    if (path.startsWith('drawings')) await expect(page.locator('#stage [data-part]').first()).toBeAttached();
    const low = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>('header a, main :is(a, button, summary), footer a')]
      .filter((e) => e.checkVisibility() && e.getBoundingClientRect().height < 24).map((e) => `${e.textContent!.trim()}: ${e.getBoundingClientRect().height}`));
    expect(low, path).toEqual([]);
  }
});

test('on a narrow page the bill of materials is easy to read, and still a table', async ({ page }) => {
  for (const width of [390, 820]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('reference/bom/');
    const table = page.getByRole('table').first(), row = table.getByRole('row').nth(1), name = row.getByRole('cell').first();
    await expect(table.getByRole('columnheader')).toHaveText(['Part', 'Qty', 'Unit price', 'Price source', 'Supplier']);
    expect(await table.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0);
    // The name of the part has the whole width, and not a fifth of it
    expect((await name.boundingBox())!.width).toBeGreaterThan(0.95 * (await table.boundingBox())!.width);
  }
});

test('the navigation takes the configuration along', async ({ page }) => {
  await page.goto('?config=v0&part=battery');
  const nav = page.getByRole('navigation', { name: 'Main' });
  await expect(nav.getByRole('link', { name: 'Docs' })).toHaveAttribute('href', '/robot/start-here/today/?config=v0');
  await nav.getByRole('link', { name: 'Simulate' }).click();
  await expect(page).toHaveURL(/\/robot\/simulate\/\?config=v0$/);
  await expect(page.getByRole('main')).toContainText(configs.configs[0].name);
  await page.goBack();
  await expect(page).toHaveURL(/\/robot\/\?config=v0&part=battery$/);
});

const robotNav = (page: Page) => page.getByRole('navigation', { name: 'Robot' });

test('the 3D view and the drawings share a second line of links, in the same place, and "Robot" is marked on both', async ({ page }, { project }) => {
  for (const width of project.name === 'phone' ? [320, 360, 390] : [820, 1440]) {
    await page.setViewportSize({ width, height: 844 });
    const places: unknown[] = [];
    for (const [path, active, mark] of [['', '3D view', 'page'], ['drawings/', 'Drawings', 'true']]) {
      await page.goto(path);
      await page.evaluate(() => document.fonts.ready.then(() => 0));
      const links = robotNav(page).getByRole('link');
      await expect(links).toHaveText(['3D view', 'Drawings'], { useInnerText: true });
      await expect(robotNav(page).locator('[aria-current]')).toHaveText(active, { useInnerText: true });
      await expect(robotNav(page).locator('[aria-current]')).toHaveAttribute('aria-current', 'page');
      await expect(page.getByRole('navigation', { name: 'Main' }).locator('[aria-current]')).toHaveText('Robot');
      await expect(page.getByRole('navigation', { name: 'Main' }).locator('[aria-current]')).toHaveAttribute('aria-current', mark);
      const boxes = await links.evaluateAll((all) => all.map((e) => { const { x, y, width, height } = e.getBoundingClientRect(); return { x, y, width, height }; }));
      expect(boxes[0].y, 'one line').toBe(boxes[1].y);
      for (const { width: wide, height } of boxes) expect(Math.min(wide, height)).toBeGreaterThanOrEqual(44);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
      places.push(boxes);
    }
    expect(places[0], `at ${width}`).toEqual(places[1]);
  }
  for (const path of ['simulate/', 'start-here/try-in-browser/', 'reference/specs/']) {
    await page.goto(path);
    await expect(robotNav(page)).toHaveCount(0);
  }
});

test('the second line takes the part and the language from the 3D view to the drawings and back, also with the keyboard', async ({ page }) => {
  await page.goto('?config=v0&part=wheel_right');
  await expect(robotNav(page).getByRole('link', { name: 'Drawings' })).toHaveAttribute('href', '/robot/drawings/?config=v0&part=wheel_right');
  await robotNav(page).getByRole('link', { name: '3D view' }).focus();
  await page.keyboard.press('Tab');
  await expect(robotNav(page).getByRole('link', { name: 'Drawings' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/robot\/drawings\/\?config=v0&part=wheel_right$/);
  await expect(page.locator('#stage[data-shows="welded-plates"]')).toBeVisible(); // the sheet that shows this part
  await expect(page.locator('#card-wheel_right')).toBeVisible();
  await page.getByRole('link', { name: 'Español', exact: true }).click();
  await expect(robotNav(page).getByRole('link')).toHaveText(['Vista 3D', 'Planos'], { useInnerText: true });
  await robotNav(page).getByRole('link', { name: 'Vista 3D' }).click();
  await expect(page).toHaveURL(/\/robot\/\?/);
  const asked = () => Object.fromEntries(new URL(page.url()).searchParams);
  expect(asked()).toEqual({ config: 'v0', part: 'wheel_right', lang: 'es' });
  // Another part, and the language of the drawings is still there
  await openGroups(page);
  await page.locator('details[data-part=battery] summary').click();
  await robotNav(page).getByRole('link', { name: 'Drawings' }).click();
  await expect(page).toHaveURL(/\/robot\/drawings\/\?/);
  expect(asked()).toEqual({ config: 'v0', part: 'battery', lang: 'es' });
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Planos', { useInnerText: true });
});

test('a documentation page has the same menu, beside its own list of pages', async ({ page }) => {
  await page.goto('reference/specs/');
  const nav = page.getByRole('navigation', { name: 'Main' });
  await expect(nav.locator('a')).toHaveText(['Robot', 'Simulate', 'Docs', 'Blog', 'Contact']);
  for (const name of ['Robot', 'Simulate', 'Docs', 'Blog']) await expect(nav.getByRole('link', { name })).toBeInViewport();
  await expect(nav.locator('[aria-current]')).toHaveText('Docs');
  await expect(page.getByRole('link', { name: 'Onirik Labs, home' })).toHaveAttribute('href', '/');
  const menu = page.getByRole('button', { name: 'Menu' });
  if (await menu.isVisible()) await menu.click();
  await expect(page.getByRole('navigation', { name: 'Documentation' }).getByRole('link', { name: 'Bill of materials' })).toBeVisible();
  if (await menu.isVisible()) await menu.click();
  await nav.getByRole('link', { name: 'Robot' }).click();
  await expect(page).toHaveURL(/\/robot\/$/);
});

test('a page has nothing that one cannot reach, or that lies over something else, on any width', async ({ page }) => {
  for (const width of [320, 360, 390, 700, 800, 820, 1024, 1152, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const path of ['reference/specs/', 'start-here/try-in-browser/', 'drawings/', 'drawings/?lang=es&part=wheel_bracket_left']) {
      await page.goto(path);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${path} at ${width}`).toBeLessThanOrEqual(0);
      const hidden = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>('header :is(a, button, select), .sl-menu-button, mobile-starlight-toc summary')]
        .filter((e) => e.checkVisibility({ visibilityProperty: true })).filter((e) => {
          const { x, y, width, height } = e.getBoundingClientRect(), top = document.elementFromPoint(x + width / 2, y + height / 2);
          return !top || !(e.contains(top) || top.contains(e) && top.matches('label'));
        }).map((e) => e.getAttribute('aria-label') ?? e.textContent!.trim()));
      expect(hidden, `${path} at ${width}`).toEqual([]);
    }
  }
});

// Where scripts run, the CSS gives the layout of the scripts from the first paint (one step, the tools of the drawings). A script that never arrives must not take anything away
test('without the scripts of the site, every step of a tutorial and every drawing can still be reached', async ({ page, request, faults }) => {
  await page.route('**/_astro/*.js', (route) => route.abort());
  for (const path of ['build-v0', 'motor-test', 'table-tests', 'fit-parts', 'wire-v0', 'fit-battery'].map((name) => `start-here/${name}/`)) {
    await page.goto(path);
    const steps = await page.locator('[data-step]').evaluateAll((all) => all.map((e) => e.id));
    expect(steps.length, path).toBeGreaterThan(1);
    await expect(page.locator(`#${steps[1]}`), path).toBeHidden(); // one step at a time, also before a script
    await page.locator('[data-top] summary').click();
    for (const id of steps) {
      await page.locator(`[data-top] a[href="#${id}"]`).click();
      await expect(page.locator(`#${id}`), `${path}#${id}`).toBeVisible();
    }
  }
  await page.goto('drawings/');
  await expect(page.locator('#stage svg')).toBeVisible();
  const sheets = await page.locator('[data-sheet]').evaluateAll((all) => all.map((e) => [(e as HTMLAnchorElement).href, (e as HTMLElement).dataset.es!]));
  expect(sheets.length).toBeGreaterThan(1);
  for (const href of sheets.flat()) expect((await request.get(href)).status(), href).toBe(200);
  expect(faults.splice(0).filter((fault) => !fault.includes('/_astro/') && !fault.includes('ERR_FAILED')), 'only the blocked scripts').toEqual([]);
});

test('the documentation is light at first, also where the computer prefers dark, and the switch gives dark', async ({ page }, { project }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.goto('reference/specs/');
  const html = page.locator('html');
  await expect(html).toHaveAttribute('data-theme', 'light');
  const phone = project.name === 'phone';
  if (phone) await page.getByRole('button', { name: 'Menu' }).click();
  const choice = page.getByRole('combobox', { name: 'Select theme' }).filter({ visible: true });
  await expect(choice).toHaveValue('light');
  await choice.selectOption('dark');
  await expect(html).toHaveAttribute('data-theme', 'dark');
  await page.goto('reference/bom/');
  await expect(html).toHaveAttribute('data-theme', 'dark');
  if (phone) await page.getByRole('button', { name: 'Menu' }).click();
  await choice.selectOption('auto');
  await page.emulateMedia({ colorScheme: 'light' });
  await expect(html).toHaveAttribute('data-theme', 'light');
});

test('a dark theme that the first version of the pages stored by itself does not stay', async ({ page }) => {
  await page.goto('drawings/'); // no theme here, so nothing is stored yet
  await page.evaluate(() => { localStorage.clear(); localStorage.setItem('starlight-theme', 'dark'); });
  await page.goto('reference/specs/');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
});

for (const theme of ['light', 'dark'] as const) {
  test(`all text is readable in the ${theme} theme`, async ({ page }) => {
    await page.addInitScript((name) => { localStorage.setItem('starlight-theme', name); localStorage.setItem('oni-look', 'proof'); }, theme);
    // The robot, drawings and simulate pages are always light
    for (const path of [...(theme === 'light' ? shells : []), 'reference/bom/', 'reference/specs/', 'start-here/today/', 'start-here/try-in-browser/']) {
      await page.goto(path);
      if (!shells.includes(path)) await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
      const faint = await page.evaluate(() => {
        const pen = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true })!;
        // What one sees when these colours lie on top of each other, from the page up
        const mix = (colours: string[]) => {
          pen.clearRect(0, 0, 1, 1);
          for (const colour of colours) { pen.fillStyle = colour; pen.fillRect(0, 0, 1, 1); }
          return [...pen.getImageData(0, 0, 1, 1).data].slice(0, 3);
        };
        const light = (rgb: number[]) => rgb.map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
        const found = new Set<string>(), walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          const element = node.parentElement!, style = getComputedStyle(element), box = element.getBoundingClientRect();
          if (!node.nodeValue!.trim() || !element.checkVisibility({ visibilityProperty: true }) || box.width < 2 || element.closest('script, style')) continue;
          const behind: string[] = [];
          for (let e: Element | null = element; e; e = e.parentElement) behind.unshift(getComputedStyle(e).backgroundColor);
          const [a, b] = [light(mix(behind)), light(mix([...behind, style.color]))], ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
          const size = parseFloat(style.fontSize), large = size >= 24 || (size >= 18.66 && Number(style.fontWeight) >= 700);
          if (ratio < (large ? 3 : 4.5)) found.add(`${ratio.toFixed(2)}: ${node.nodeValue!.trim().slice(0, 40)}`);
        }
        return [...found];
      });
      expect(faint, path).toEqual([]);
    }
  });
}

test('a link that cannot be followed shows the default and says why', async ({ page }) => {
  const notices = page.locator('#config-notices');
  await page.goto('?config=v0');
  await expect(notices).toBeEmpty();
  for (const path of ['', 'drawings/']) { // old links to modules that are gone
    await page.goto(`${path}?config=v0-cover-deck`);
    await expect(page).toHaveURL(new RegExp(`/robot/${path}\\?config=v0$`));
    await expect(notices.getByText('a configuration that does not exist')).toBeVisible();
  }
  await page.goto('?config=v0-mast');
  await expect(page).toHaveURL(/\?config=v0$/);
  await expect(notices).toContainText(configs.modules.find((m) => m.id === 'mast')!.reason);
  await page.goto('drawings/?config=v9&part=%3Cimg%3E');
  await expect(page).toHaveURL(/\?config=v0$/);
  await expect(notices.getByText('a configuration that does not exist')).toBeVisible();
  await expect(notices.getByText('a part that does not exist')).toBeVisible();
});

test('search finds a documentation page', async ({ page }) => {
  await page.goto('reference/specs/');
  await page.locator('button[data-open-modal]').click();
  await page.getByRole('textbox', { name: 'Search' }).fill('battery');
  await expect(page.locator('.pagefind-ui__result').first()).toBeVisible();
});

test.describe('without JavaScript', () => {
  test.use({ javaScriptEnabled: false });
  test('the pages show their content from the data', async ({ page }) => {
    await page.goto('');
    for (const { name, reason } of configs.modules) {
      await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
      await expect(page.getByText(reason).first()).toBeVisible();
    }
    await page.goto('drawings/');
    for (const { files } of configs.configs) await expect(page.locator(`a[href="/robot/${files.step}"]`)).toBeVisible();
  });
});

test('the test server stops when the program that started it is killed', async ({}, { project }) => {
  test.skip(project.name === 'phone', 'has no window');
  const starter = spawn(process.execPath, ['-e', `const child = require('node:child_process').spawn(process.execPath, ['scripts/serve.mjs', '0'], { stdio: 'ignore' }); console.log(String(child.pid))`], { cwd: docs });
  const server = Number((await createInterface(starter.stdout)[Symbol.asyncIterator]().next()).value);
  expect(server).toBeGreaterThan(1);
  const runs = () => { try { process.kill(server, 0); return true; } catch { return false; } };
  await new Promise((resolve) => setTimeout(resolve, 1500));
  const ran = runs();
  starter.kill('SIGKILL'); // before the check, so that a failure leaves nothing behind
  expect(ran).toBe(true);
  await expect.poll(runs).toBe(false);
});

test('the licences of what the site ships are published and match the packages', async ({ request }) => {
  const notices = await (await request.get('/robot/third-party-notices.txt')).text();
  const shipped = ['@fontsource/barlow/LICENSE', '@fontsource/barlow-semi-condensed/LICENSE', 'three/LICENSE', '@astrojs/starlight/LICENSE', 'astro/LICENSE', '@expressive-code/core/LICENSE', 'pagefind/LICENSE/LICENSE', '@sparkjsdev/spark/LICENSE'];
  for (const file of shipped) expect(notices, file).toContain(readFileSync(join(docs, 'node_modules', file), 'utf8').trim());
  // A font that is added later needs its licence here too
  const { dependencies } = JSON.parse(readFileSync(join(docs, 'package.json'), 'utf8'));
  for (const font of Object.keys(dependencies).filter((name) => name.startsWith('@fontsource'))) expect(shipped).toContain(`${font}/LICENSE`);
});

test('colours are only in tokens.css', () => {
  const found = globSync('src/**/*.{astro,ts,css}', { cwd: docs }).filter((file) => !file.endsWith('styles/tokens.css')).flatMap((file) => {
    const colours = readFileSync(join(docs, file), 'utf8').match(/#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})(?![\w-])|\b0x[0-9a-f]{6}\b/gi) ?? [];
    return colours.map((colour) => `${file}: ${colour}`);
  });
  expect(found).toEqual([]);
});
