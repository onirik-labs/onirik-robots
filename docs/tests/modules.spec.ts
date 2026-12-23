// Modules that can be selected. The robot has none yet, so these tests open a second build of the site, which has the two example modules of
// tools/tests/example_modules.py: a lid on top of the frame and a tray in its opening. make docs-test builds it.
import { readFileSync } from 'node:fs';
import type { Page } from '@playwright/test';
import type configsJson from '../src/data/configs.json';
import type partsJson from '../src/data/parts.json';
import { mass, price } from '../src/scripts/format.ts';
import { clickPart, open, still, view } from './robot-view.ts';
import { expect, openGroups, test } from './site.ts';

const read = (name: string) => JSON.parse(readFileSync(new URL(`../../.example-site/docs/src/data/${name}.json`, import.meta.url), 'utf8'));
const configs: typeof configsJson = read('configs'), parts: typeof partsJson = read('parts');
const part = (id: string) => parts.parts.find((p) => p.id === id)!;
const config = (id: string) => configs.configs.find((c) => c.id === id)!;
const lid = (page: Page) => page.getByRole('switch', { name: 'Example lid' });
const card = (page: Page, id: string) => page.locator(`[data-card="${id}"]`);
const sheet = (page: Page, id: string) => page.locator(`#stage[data-shows="${id}"]:not([aria-busy])`);

test.use({ contextOptions: { reducedMotion: 'reduce' } });

test('switching a module on changes the model, the numbers, the file and the address', async ({ page }) => {
  await open(page);
  const totals = page.getByRole('region', { name: 'Modules' });
  const expected = (id: string) => [config(id).name, mass(config(id).mass_kg), price(config(id).cost.eur, configs.currency), ...Object.values(config(id).dimensions_mm).map((n) => n.toLocaleString('en'))];
  for (const text of expected('v0')) await expect(totals).toContainText(text);
  await lid(page).check();
  await expect(page).toHaveURL(/\?config=v0-lid$/);
  for (const text of expected('v0-lid')) await expect(totals).toContainText(text);
  const { name, mass_kg, cost } = config('v0-lid');
  await expect(totals.getByRole('status')).toHaveText(`${name}. Mass ${mass(mass_kg)}. Parts ${price(cost.eur, configs.currency)}.`);
  await expect(totals.getByRole('link', { name: 'STEP file' })).toHaveAttribute('href', `/robot/${config('v0-lid').files.step}`);
  await still(page);
  expect((await view(page, 'visibleParts')).sort()).toEqual(config('v0-lid').parts.filter((p) => part(p).solid).sort());
  await clickPart(page, 'lid_plate');
  expect(await view(page, 'selected')).toBe('lid_plate');
  await page.getByRole('switch', { name: 'Example tray' }).check();
  for (const text of expected('v0-lid-tray')) await expect(totals).toContainText(text);
  await lid(page).uncheck(); // the lid goes, and its part with it
  await expect(page).toHaveURL(/\?config=v0-tray$/);
});

test('a system without a part in this configuration has no heading, and only its parts are in the list', async ({ page }) => {
  await page.goto('?config=v0');
  await openGroups(page);
  const covers = page.getByRole('heading', { name: 'Covers', exact: true }), names = page.locator('details[data-part]:visible summary');
  await expect(page.getByRole('heading', { name: 'Frame', exact: true })).toBeVisible();
  await expect(covers).toBeHidden();
  await expect(names).toHaveCount(config('v0').parts.length);
  await lid(page).check();
  await expect(covers).toBeVisible();
  await expect(names).toHaveCount(config('v0').parts.length + 1);
});

test('a link opens the configuration and the part, with the modules in any order', async ({ page }) => {
  await open(page, '?config=v0-tray-lid&part=lid_plate');
  await expect(page).toHaveURL(/\?config=v0-lid-tray&part=lid_plate$/);
  await expect(page.locator('#config-notices')).toBeEmpty();
  expect(await view(page, 'visibleParts')).toContain('tray_panel');
  await expect(lid(page)).toBeChecked();
  // The mass is written one way on the whole page
  const kg = mass(part('lid_plate').spec.find((s) => s.label === 'Mass')!.value as number);
  await expect(page.locator('[data-configurator]')).toContainText(`+${kg}`);
  await expect(page.locator('[data-part-panel]').getByRole('row', { name: 'Mass' })).toContainText(kg);
  // A part that the configuration does not have
  await page.goto('?config=v0&part=lid_plate');
  await expect(page.locator('#config-notices')).toContainText('is not part of');
});

test('every page takes the configuration along', async ({ page }) => {
  await page.goto('?config=v0-lid&part=lid_plate');
  await expect(page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Docs' })).toHaveAttribute('href', '/robot/start-here/today/?config=v0-lid');
  await page.getByRole('navigation', { name: 'Robot' }).getByRole('link', { name: 'Drawings' }).click();
  await expect(page).toHaveURL(/\/robot\/drawings\/\?config=v0-lid&part=lid_plate$/);
  await expect(sheet(page, 'example-lid')).toBeVisible();
  await expect(page.locator('[data-config="v0-lid"]')).toHaveAttribute('data-current', '');
  await expect(card(page, 'lid_plate').getByRole('link', { name: 'Open in 3D' })).toHaveAttribute('href', '/robot/?config=v0-lid&part=lid_plate');
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Simulate' }).click();
  await expect(page).toHaveURL(/\/robot\/simulate\/\?config=v0-lid$/);
  await expect(page.getByRole('main')).toContainText(config('v0-lid').name);
  await page.goto('cad/?config=v0-lid&part=lid_plate');
  await expect(page).toHaveURL(/\/robot\/drawings\/\?config=v0-lid&part=lid_plate$/);
});

test('a part of a module that is tapped on its drawing takes the configuration that has the module', async ({ page }, { project }) => {
  await page.goto('drawings/?sheet=example-tray');
  await expect(sheet(page, 'example-tray')).toBeVisible();
  const tray = page.locator('#stage [data-part="tray_panel"]').first();
  await tray.scrollIntoViewIfNeeded();
  const { x, y, width, height } = (await tray.boundingBox())!, at = [x + width / 2, y + height * 0.2] as const;
  await (project.name.endsWith('phone') ? page.touchscreen.tap(...at) : page.mouse.click(...at));
  await expect(page).toHaveURL(/config=v0-tray&part=tray_panel$/);
  await expect(card(page, 'tray_panel').getByRole('link', { name: 'Open in 3D' })).toHaveAttribute('href', '/robot/?config=v0-tray&part=tray_panel');
});

test('the build notes link to a part of a module with the configuration that has it', async ({ page }) => {
  await page.goto('reference/build-notes/');
  await expect(page.locator('.uses a[href*="part=lid_plate"]')).toHaveAttribute('href', '/robot/?config=v0-lid&part=lid_plate');
});

test('on a phone the robot stays in sight above the modules', async ({ page }, { project }) => {
  test.skip(!project.name.endsWith('phone'), 'elsewhere they are side by side');
  await open(page);
  await lid(page).scrollIntoViewIfNeeded();
  await lid(page).tap();
  await expect(page).toHaveURL(/\?config=v0-lid$/);
  const [robotBox, lidBox] = [(await page.locator('[data-view]').boundingBox())!, (await lid(page).boundingBox())!];
  expect(robotBox.y).toBeGreaterThanOrEqual(0);
  expect(lidBox.y).toBeGreaterThan(robotBox.y + robotBox.height);
});

test('without WebGL the switches still change the numbers', async ({ page }) => {
  await page.addInitScript(() => { HTMLCanvasElement.prototype.getContext = () => null; });
  await page.goto('');
  await expect(page.locator('[data-message]')).toContainText('cannot show the robot in 3D');
  await lid(page).check();
  await expect(page.locator('[data-total=price]')).toHaveText(price(config('v0-lid').cost.eur, configs.currency));
});

test('with reduced motion a change is there at once', async ({ page }) => {
  await open(page);
  const before = await view(page, 'frames');
  await lid(page).check();
  await still(page);
  expect((await view(page, 'frames')) - before).toBeLessThanOrEqual(2);
});

test.describe('with movement', () => {
  test.use({ contextOptions: { reducedMotion: 'no-preference' } });
  test('a module glides into place, then everything stops', async ({ page }) => {
    await open(page);
    const before = await view(page, 'frames');
    await lid(page).check();
    await still(page);
    expect((await view(page, 'frames')) - before).toBeGreaterThan(3);
  });
});
