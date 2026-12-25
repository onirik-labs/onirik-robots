// The page with the drawings: zoom and move, tap a part, both languages, the files, the old address, and the page without JavaScript.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Page } from '@playwright/test';
import build from '../src/data/build.json' with { type: 'json' };
import configs from '../src/data/configs.json' with { type: 'json' };
import parts from '../src/data/parts.json' with { type: 'json' };
import wiring from '../src/data/wiring.json' with { type: 'json' };
import { card } from '../src/scripts/drawing-data.ts';
import { crowded, expect, test } from './site.ts';

const phone = () => test.info().project.name === 'phone';
const sheets = [...build.drawings, ...wiring.drawings];
const stage = (page: Page) => page.locator('#stage');
const shown = (page: Page, id: string) => page.locator(`[data-card="${id}"]`);

async function open(page: Page, query = '', sheet = 'frame') {
  await page.goto(`drawings/${query}`);
  await ready(page, sheet);
}
const ready = (page: Page, sheet: string) => expect(page.locator(`#stage[data-shows="${sheet}"]:not([aria-busy])`)).toBeVisible();
/** How many times larger than the whole sheet. */
const zoomed = (page: Page) => stage(page).locator('svg').evaluate((e) => {
  const svg = e as unknown as SVGSVGElement, [, , width, height] = svg.dataset.whole!.split(' ').map(Number), seen = svg.viewBox.baseVal;
  return Math.max(width, (height * seen.width) / seen.height) / seen.width;
});
const place = (page: Page) => stage(page).locator('svg').evaluate((e) => { const { x, y } = (e as unknown as SVGSVGElement).viewBox.baseVal; return { x, y }; });
/** A tap or a click at a spot of a part, from 0 to 1 across its box. */
async function tap(page: Page, id: string, across = 0.5, along = 0.5) {
  const part = stage(page).locator(`[data-part="${id}"]`).first();
  await part.scrollIntoViewIfNeeded();
  const { x, y, width, height } = (await part.boundingBox())!, at = [x + width * across, y + height * along] as const;
  await (phone() ? page.touchscreen.tap(...at) : page.mouse.click(...at));
}
/** Fingers on the screen: each step is the list of their places. */
async function fingers(page: Page, steps: [number, number][][]) {
  const client = await page.context().newCDPSession(page);
  for (const [i, touchPoints] of steps.entries()) {
    await client.send('Input.dispatchTouchEvent', { type: i ? 'touchMove' : 'touchStart', touchPoints: touchPoints.map(([x, y], id) => ({ x, y, id })) });
    await page.waitForTimeout(16);
  }
  await client.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
}
async function middle(page: Page) {
  await stage(page).evaluate((e) => e.scrollIntoView({ block: 'center' }));
  const { x, y, width, height } = (await stage(page).boundingBox())!;
  return { x: x + width / 2, y: y + height / 2 };
}

test('every sheet opens from the list, and its address opens it again', async ({ page }) => {
  await open(page);
  const list = page.getByRole('navigation', { name: 'Sheets' });
  await expect(list.getByRole('link')).toHaveCount(sheets.length);
  for (const { id, title } of sheets) {
    await list.locator(`[data-sheet="${id}"]`).click();
    await ready(page, id);
    await expect(list.locator('[aria-current]')).toHaveAttribute('data-sheet', id);
    await expect(stage(page)).toHaveAccessibleName(title);
    expect(await zoomed(page)).toBeCloseTo(1);
  }
  await page.reload();
  await ready(page, sheets.at(-1)!.id);
  await page.goto('drawings/?sheet=nonsense');
  await ready(page, 'frame');
});

test('the buttons zoom, and one shows the whole sheet again', async ({ page }) => {
  await open(page);
  const [larger, smaller, fit] = ['Larger', 'Smaller', 'Whole sheet'].map((name) => page.getByRole('button', { name }));
  await expect(fit).toHaveAttribute('aria-disabled', 'true');
  await larger.click();
  await larger.click();
  expect(await zoomed(page)).toBeCloseTo(2.25);
  await smaller.click();
  expect(await zoomed(page)).toBeCloseTo(1.5);
  await expect(fit).toHaveAttribute('aria-disabled', 'false');
  await fit.click();
  expect(await zoomed(page)).toBeCloseTo(1);
  for (let i = 0; i < 9; i++) await larger.click();
  expect(await zoomed(page)).toBeCloseTo(12); // and no further
});

test.describe('with a mouse', () => {
  test.beforeEach(() => test.skip(phone(), 'has no mouse'));

  test('a plain wheel scrolls the page, and ctrl with the wheel zooms at the pointer', async ({ page }) => {
    await open(page);
    const box = (await stage(page).boundingBox())!, at = [box.x + box.width / 2, box.y + box.height * 0.3] as const;
    await page.mouse.move(...at);
    await page.mouse.wheel(0, 200);
    await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(100);
    expect(await zoomed(page)).toBeCloseTo(1);
    await page.waitForTimeout(400); // the page glides on
    await page.evaluate(() => scrollTo(0, 0));
    const under = () => stage(page).locator('svg').evaluate((e, [x, y]) => {
      const { x: u, y: v } = new DOMPoint(x, y).matrixTransform((e as unknown as SVGSVGElement).getScreenCTM()!.inverse());
      return [u, v];
    }, at);
    const before = await under();
    await page.keyboard.down('Control');
    for (let i = 0; i < 4; i++) await page.mouse.wheel(0, -50);
    await page.keyboard.up('Control');
    await expect.poll(() => zoomed(page)).toBeGreaterThan(3);
    for (const [i, value] of (await under()).entries()) expect(Math.abs(value - before[i])).toBeLessThan(0.5); // mm on the sheet
  });

  test('a drag moves a sheet that is zoomed in, and does not choose a part', async ({ page }) => {
    await open(page);
    await page.getByRole('button', { name: 'Larger' }).click();
    await page.getByRole('button', { name: 'Larger' }).click();
    const { x, y } = await middle(page), before = await place(page);
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x - 60, y - 40, { steps: 4 });
    await page.mouse.up();
    const after = await place(page);
    expect(after.x).toBeGreaterThan(before.x);
    expect(after.y).toBeGreaterThan(before.y);
    await expect(page).not.toHaveURL(/part=/);
  });
});

test.describe('with fingers', () => {
  test.beforeEach(() => test.skip(!phone(), 'has no touch screen'));

  test('a swipe over the whole sheet scrolls the page, and over a larger one it moves the sheet', async ({ page }) => {
    await open(page);
    const at = await middle(page), swipe: [number, number][][] = Array.from({ length: 12 }, (_, i) => [[at.x, at.y - i * 12]]);
    const top = await page.evaluate(() => scrollY);
    await fingers(page, swipe);
    await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(top + 60);
    await page.waitForTimeout(500); // the page glides on
    await page.getByRole('button', { name: 'Larger' }).click();
    await page.getByRole('button', { name: 'Larger' }).click();
    await middle(page);
    const before = await place(page), still = await page.evaluate(() => scrollY);
    await fingers(page, swipe);
    expect((await place(page)).y).toBeGreaterThan(before.y + 5);
    expect(await page.evaluate(() => scrollY)).toBe(still);
    await expect(page).not.toHaveURL(/part=/);
    // There is always some page beside the drawing to scroll with
    expect((await stage(page).boundingBox())!.height).toBeLessThan(844 * 0.75);
  });

  test('two fingers zoom, and a double tap zooms in and out', async ({ page }) => {
    await open(page);
    const { x, y } = await middle(page);
    await fingers(page, Array.from({ length: 10 }, (_, i) => [[x - 30 - i * 8, y], [x + 30 + i * 8, y]]));
    expect(await zoomed(page)).toBeGreaterThan(2.5);
    await expect(page).not.toHaveURL(/part=/);
    await page.getByRole('button', { name: 'Whole sheet' }).click();
    // The taps say when they were, 100 ms apart: a slow machine takes longer than a double tap may (DOUBLE in drawing-view.ts) to send them
    const client = await page.context().newCDPSession(page);
    const twice = async () => {
      const start = Date.now() / 1000;
      for (const at of [0, 0.1]) {
        await client.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }], timestamp: start + at });
        await client.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [], timestamp: start + at + 0.03 });
      }
    };
    await twice();
    await expect.poll(() => zoomed(page)).toBeCloseTo(3);
    await page.waitForTimeout(400);
    await twice();
    await expect.poll(() => zoomed(page)).toBeCloseTo(1);
  });

  test('a finger beside a small part still gets it, and the card comes into the window', async ({ page }) => {
    await open(page, '?sheet=floor-layout', 'floor-layout');
    const small = stage(page).locator('[data-part="stud_plus"]'), box = (await small.boundingBox())!;
    expect(Math.min(box.width, box.height)).toBeLessThan(24);
    await tap(page, 'stud_plus', 1.4);
    await expect(shown(page, 'stud_plus').getByRole('heading')).toBeInViewport();
  });

  test('the page fits 390 pixels, also in Spanish with a part, and every sheet can be reached', async ({ page }) => {
    for (const [query, sheet] of [['', 'frame'], ['?lang=es&part=wheel_bracket_left', 'wheel-bracket']]) {
      await open(page, query, sheet);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
      const { x, width } = (await stage(page).boundingBox())!;
      expect(width).toBeGreaterThan(340);
      expect(x + width).toBeLessThanOrEqual(390);
      for (const button of await page.locator('.tools button').all()) expect((await button.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    }
    const last = page.locator('[data-sheet]').last();
    await last.scrollIntoViewIfNeeded();
    await last.tap();
    await ready(page, sheets.at(-1)!.id);
  });
});

test('full screen shows the sheet alone, the wheel zooms there, and Escape brings the page back', async ({ page }) => {
  await open(page, '?sheet=wheel-bracket', 'wheel-bracket');
  await page.getByRole('button', { name: 'Full screen' }).click();
  const full = page.getByRole('dialog', { name: 'Drawing' }), { width, height } = page.viewportSize()!;
  await expect(full).toBeVisible();
  await expect(full.getByText('No DXF file: the bend allowance is not known.').filter({ visible: true }).first()).toBeVisible();
  const box = (await stage(page).boundingBox())!;
  expect(box.height).toBeGreaterThan(height * 0.7);
  expect(box.y + box.height).toBeLessThanOrEqual(height);
  expect(box.x + box.width).toBeLessThanOrEqual(width);
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.wheel(0, -200);
  await expect.poll(() => zoomed(page)).toBeGreaterThan(1.1);
  await page.getByRole('button', { name: 'Larger' }).click();
  await expect(full).toBeVisible();
  await page.getByRole('button', { name: 'Whole sheet' }).click();
  await tap(page, 'wheel_bracket_right', 0.5, 0.1);
  await expect(shown(page, 'wheel_bracket_right')).toBeInViewport({ ratio: 0.5 });
  await page.keyboard.press('Escape');
  await expect(full).toBeHidden();
  await expect(page.getByRole('button', { name: 'Full screen' })).toBeFocused();
  await expect(page.locator('main #viewer')).toBeVisible();
  // The button does the same
  await page.getByRole('button', { name: 'Full screen' }).click();
  await full.locator('[data-full]').click();
  await expect(full).toBeHidden();
});

test('a tap on a part shows its size, material, quantity and files, and leads to the 3D view', async ({ page, request }) => {
  await open(page, '?sheet=floor-plate', 'floor-plate');
  await expect(page.getByText('Tap a part of the drawing')).toBeVisible();
  await tap(page, 'floor_plate', 0.5, 0.3);
  await expect(page).toHaveURL(/sheet=floor-plate&config=v0&part=floor_plate$/);
  const facts = shown(page, 'floor_plate');
  await expect(facts).toBeInViewport({ ratio: 0.5 });
  for (const text of ['Floor plate', '600 × 450 × 1 mm', build.drawings.find((d) => d.id === 'floor-plate')!.material, 'Quantity', '1']) await expect(facts).toContainText(text);
  await expect(stage(page).locator('[data-part="floor_plate"]')).toHaveAttribute('aria-pressed', 'true');
  for (const kind of ['STEP', 'DXF']) {
    const href = await facts.getByRole('link', { name: new RegExp(`^${kind}`) }).getAttribute('href');
    expect((await request.get(href!)).status(), href!).toBe(200);
  }
  const model = facts.getByRole('link', { name: 'Open in 3D' });
  await expect(model).toHaveAttribute('href', '/robot/?config=v0&part=floor_plate');
  await facts.getByRole('button', { name: 'Close' }).click();
  await expect(page).not.toHaveURL(/part=/);
  await expect(page.getByText('Tap a part of the drawing')).toBeVisible();
  await page.waitForTimeout(400); // a second tap at the same place within 350 ms is a double tap, which zooms and chooses nothing (DOUBLE in drawing-view.ts)
  await tap(page, 'floor_plate', 0.5, 0.3);
  await model.click();
  await expect(page).toHaveURL(/\/robot\/\?config=v0&part=floor_plate$/);
  await page.locator('[data-part-panel]').getByRole('link', { name: 'See its drawing' }).click();
  await ready(page, 'floor-plate');
  await expect(facts).toBeVisible();
});

test('the keyboard and the list of parts do the same as a tap', async ({ page }) => {
  await open(page);
  const rail = stage(page).getByRole('button', { name: 'Top rail, left' });
  await rail.focus();
  await page.keyboard.press('Enter');
  await expect(shown(page, 'rail_top_left')).toContainText('600 mm');
  await expect(page).toHaveURL(/part=rail_top_left$/);
  await shown(page, 'rail_top_left').getByRole('button', { name: 'Close' }).click();
  const choice = page.locator('.help').getByRole('button', { name: 'Top cross tube, front' });
  await choice.click();
  await expect(shown(page, 'cross_top_front')).toContainText('370 mm');
  await expect(shown(page, 'cross_top_front').getByRole('heading')).toBeFocused();
  await shown(page, 'cross_top_front').getByRole('button', { name: 'Close' }).click();
  await expect(choice).toBeFocused();
  await stage(page).focus();
  await page.keyboard.press('+');
  expect(await zoomed(page)).toBeCloseTo(1.5);
  const before = await place(page);
  await page.keyboard.press('ArrowDown');
  expect((await place(page)).y).toBeGreaterThan(before.y);
  await page.keyboard.press('0');
  expect(await zoomed(page)).toBeCloseTo(1);
  await expect(stage(page)).toHaveAccessibleDescription(/Plus and minus zoom/);
});

test('the switch turns the page and the sheet to Spanish, keeps the zoom, and a link keeps the language', async ({ page }) => {
  await open(page, '?sheet=welded-plates', 'welded-plates');
  await page.getByRole('button', { name: 'Larger' }).click();
  await page.getByRole('link', { name: 'Español', exact: true }).click();
  await expect(page).toHaveURL(/\?sheet=welded-plates&lang=es$/);
  await expect(page.locator('html')).toHaveAttribute('data-lang', 'es');
  await expect(stage(page).locator('svg')).toHaveAttribute('lang', 'es');
  await expect(stage(page)).toContainText('Soportes de rueda');
  await expect(stage(page)).toContainText('187,5'); // a decimal comma
  expect(await zoomed(page)).toBeCloseTo(1.5);
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(/Planos/);
  await expect(page.getByText('Nadie ha revisado todavía el texto en español.')).toBeVisible();
  await page.reload();
  await ready(page, 'welded-plates');
  await expect(page.getByRole('button', { name: 'Pantalla completa' })).toBeVisible();
  // From the list of the sheet: here the bracket is two small outlines among the tubes, and on a phone a finger on them gets a tube
  await page.locator('[data-about="welded-plates"] [data-choose="wheel_bracket_right"]').click();
  await expect(shown(page, 'wheel_bracket_right')).toBeVisible();
  for (const text of ['Soporte de rueda, derecho', '90 × 100 × 5 mm', 'Acero']) await expect(shown(page, 'wheel_bracket_right')).toContainText(text);
  await page.getByRole('link', { name: 'English', exact: true }).click();
  await expect(page).toHaveURL(/\?sheet=welded-plates&config=v0&part=wheel_bracket_right$/);
  await expect(stage(page).locator('svg')).toHaveAttribute('lang', 'en');
  await expect(page.getByText('Nadie ha revisado')).toBeHidden();
});

test('in Spanish no English text is left, and in English no Spanish', async ({ page }) => {
  const visible = () => page.locator('main').evaluate((main) => {
    const found: string[] = [], walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = node.nodeValue!.trim(), element = node.parentElement!;
      if (text && element.checkVisibility() && !element.closest('script, style')) found.push(text);
    }
    return found;
  });
  const changed = Object.entries(build.es as Record<string, string>).filter(([en, es]) => en !== es);
  await open(page, '?lang=es');
  const [es, english] = [await visible(), new Set(changed.map(([en]) => en))];
  expect(es.filter((text) => english.has(text))).toEqual([]);
  await open(page);
  const [en, words] = [await visible(), new Set(changed.map(([, text]) => text))];
  expect(en.filter((text) => words.has(text))).toEqual([]);
  expect(es.length).toBeGreaterThan(100);
});

test('no words on a sheet lie on each other or cross its border, in either language', async ({ page }) => {
  await page.goto('drawings/');
  await page.evaluate(async (files) => {
    const texts = await Promise.all(files.map(async (file) => (await fetch(file)).text()));
    document.body.replaceChildren(...texts.map((text, i) => {
      const figure = Object.assign(document.createElement('figure'), { id: files[i].replace(/.*\//, ''), className: 'test-sheet' });
      figure.append(document.importNode(new DOMParser().parseFromString(text, 'image/svg+xml').documentElement, true));
      return figure;
    }));
  }, sheets.flatMap((s) => [`/robot/${s.files.svg}`, `/robot/${s.files.svg_es}`]));
  await expect(page.locator('.test-sheet')).toHaveCount(2 * sheets.length);
  expect(await crowded(page.locator('.test-sheet'))).toEqual([]);
});

test('a link to a part opens its sheet, and one that no sheet shows goes to its line with the files', async ({ page }) => {
  await open(page, '?config=v0&part=wheel_right', card('wheel_right').sheet!);
  await expect(shown(page, 'wheel_right')).toBeVisible();
  // The sheet has the right bracket only. The left one is its mirror image
  await open(page, '?part=wheel_bracket_left', 'wheel-bracket');
  await expect(shown(page, 'wheel_bracket_left')).toContainText('This sheet shows an equal part, so that one is marked.');
  await expect(stage(page).locator('[data-part="wheel_bracket_right"]')).toHaveAttribute('aria-pressed', 'true');
  await open(page, '?config=v0&part=lidar_shelf', 'lidar-shelf');
  await expect(page.locator('[data-config="v0"]')).toHaveAttribute('data-current', '');
  await expect(shown(page, 'lidar_shelf').getByRole('link', { name: 'Open in 3D' })).toHaveAttribute('href', '/robot/?config=v0&part=lidar_shelf');
  await open(page, '?part=lidar_head');
  await expect(page.locator('tr#lidar_head')).toBeInViewport();
  await expect(page.locator('tr#lidar_head').getByRole('link', { name: /^STEP/ })).toBeVisible();
});

test('the old address of the CAD page leads here, with its configuration and part', async ({ page }) => {
  for (const [query, sheet] of [['', 'frame'], ['?config=v0&part=lidar_shelf', 'lidar-shelf'], ['?config=v0&part=wheel_bracket_left', 'wheel-bracket']]) {
    await page.goto(`cad/${query}`);
    await ready(page, sheet);
    await expect(page).toHaveURL(new RegExp(`/robot/drawings/${query ? `\\${query}` : '(\\?config=v0)?'}$`));
  }
  await page.goto('cad/?part=lidar_head');
  await expect(page.locator('tr#lidar_head')).toBeInViewport();
});

test('every sheet and part has its files, as PDF in both languages, and they are what they say', async ({ page, request }) => {
  await open(page);
  const start = async (href: string) => {
    const response = await request.get(href);
    expect(response.status(), href).toBe(200);
    return { type: response.headers()['content-type'], text: (await response.body()).subarray(0, 300).toString('latin1') };
  };
  for (const { id, files } of sheets) {
    const row = page.locator(`[data-files="${id}"]`), hrefs = await row.getByRole('link').evaluateAll((all) => all.map((a) => a.getAttribute('href')));
    const dxf = (files as { dxf?: string }).dxf;
    expect(hrefs, id).toEqual([files.pdf, files.pdf_es, ...(dxf ? [dxf] : [])].map((file) => `/robot/${file}`));
    await expect(row.getByText('Do not cut yet')).toHaveCount(0); // no sheet waits any more
  }
  for (const href of await page.locator('a[href$=".pdf"]').evaluateAll((all) => [...new Set(all.map((a) => a.getAttribute('href')!))])) {
    const { type, text } = await start(href);
    expect([type, text.slice(0, 5)], href).toEqual(['application/pdf', '%PDF-']);
  }
  for (const part of parts.parts) {
    const row = page.locator(`#parts-table tr[data-part="${part.id}"]`);
    for (const file of Object.values(part.files)) await expect(row.locator(`a[href="/robot/${file}"]`)).toHaveCount(1);
    if (!Object.keys(part.files).length) await expect(row).toContainText(/no file/);
  }
  for (const { files } of configs.configs) await expect(page.locator(`[data-config] a[href="/robot/${files.step}"]`)).toBeVisible();
  // The large button has the pack in the language of the page
  for (const [query, file] of [['', build.welder.files.en], ['?lang=es', build.welder.files.es]]) {
    await open(page, query);
    await expect(page.locator('.actions a.primary').filter({ visible: true })).toHaveAttribute('href', `/robot/${file}`);
  }
});

test('"Drawing" in the table opens the sheet of the part', async ({ page }) => {
  await open(page);
  await page.locator('tr#wheel_bracket_right').getByRole('link', { name: /^Drawing/ }).click();
  await ready(page, 'wheel-bracket');
  await expect(stage(page)).toBeInViewport();
  await expect(shown(page, 'wheel_bracket_right')).toBeVisible();
  await expect(page).toHaveURL(/part=wheel_bracket_right/);
});

test('a sheet that does not load says so, and the next one works', async ({ page, faults }) => {
  await page.route('**/floor-plate.svg', (route) => route.abort());
  await open(page);
  await page.locator('[data-sheet="floor-plate"]').click();
  await expect(page.getByText('This sheet did not load.')).toBeVisible();
  await page.locator('[data-sheet="lidar-shelf"]').click();
  await ready(page, 'lidar-shelf');
  await expect(page.getByText('This sheet did not load.')).toBeHidden();
  expect(faults.splice(0).filter((fault) => !fault.includes('ERR_FAILED'))).toEqual([]); // the browser logs the request that failed
});

test('a reader who prefers less motion sees none', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await open(page);
  await page.getByRole('button', { name: 'Larger' }).click();
  expect(await page.evaluate(() => document.getAnimations().filter((a) => a.playState === 'running' && Number(a.effect!.getComputedTiming().duration) > 1).length)).toBe(0);
});

test('the page costs little, and no page loads a CAD viewer any more', async ({ page }) => {
  const scripts = new Map<string, number>();
  page.on('response', async (response) => { if (response.request().resourceType() === 'script') scripts.set(response.url(), (await response.body()).length); });
  await page.goto('drawings/', { waitUntil: 'networkidle' });
  const bytes = [...scripts.values()].reduce((a, b) => a + b, 0);
  console.log(`scripts of the page with the drawings: ${(bytes / 1024).toFixed(1)} KB before gzip`);
  expect(bytes).toBeLessThan(100 * 1024);
  const { dependencies } = JSON.parse(readFileSync(join(import.meta.dirname, '../package.json'), 'utf8'));
  expect(Object.keys(dependencies)).not.toContain('three-cad-viewer');
});

test.describe('without JavaScript', () => {
  test.use({ javaScriptEnabled: false });
  test('the sheets and all files are plain links, and the first sheet is a picture', async ({ page, request }) => {
    await page.goto('drawings/');
    await expect(stage(page).locator('svg')).toBeVisible();
    for (const { id, files } of sheets) {
      const link = page.locator(`[data-sheet="${id}"]`);
      await expect(link).toHaveAttribute('href', `/robot/${files.svg}`);
      for (const file of [files.pdf, files.pdf_es]) await expect(page.locator(`[data-files="${id}"] a[href="/robot/${file}"]`)).toBeVisible();
    }
    // What needs a script is not there
    for (const hidden of ['.tools', '.panel', '.languages', '#parts-table .needs-js >> nth=0']) await expect(page.locator(hidden)).toBeHidden();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Drawings', { useInnerText: true });
    for (const file of Object.values(build.welder.files)) {
      await expect(page.locator(`.packs a[href="/robot/${file}"]`)).toBeVisible();
      expect((await request.get(`/robot/${file}`)).status()).toBe(200);
    }
  });
  test('the old address leads to the new one', async ({ page }) => {
    await page.goto('cad/');
    await expect(page).toHaveURL(/\/robot\/drawings\/$/);
  });
});
