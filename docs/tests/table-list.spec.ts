// The checklists of the two guides of the table: what a person ticks and writes down, on a phone or on paper. One list for everybody: each driver has its own fuse (owner, 2026-12-17).
import connections from '../src/data/connections.json' with { type: 'json' };
import motorTest from '../src/data/motor-test.json' with { type: 'json' };
import type { Page } from '@playwright/test';
import { crowded, expect, test } from './site.ts';

const path = 'start-here/first-wheel/', last = 'start-here/table-tests-checklist/', wheels = connections.checklists.wheels;
const wires = (stages: typeof wheels) => stages.flatMap((stage) => stage.wires), fields = (stages: typeof wheels) => stages.flatMap((stage) => stage.fields);
const wide = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
/** Each list, and the most sheets of paper that it may take. */
const LISTS: [string, string, typeof wheels, number][] = [['wheels', path, wheels, 6], ['last', last, connections.checklists.table_tests, 4]];

for (const [name, path, stages, sheets] of LISTS) test(`${name}: every step in its order, on the screen and on paper`, async ({ page }, { project }) => {
  test.slow();
  await page.goto(path);
  await expect(page.locator('.list:visible')).toHaveCount(1); // at once, there is nothing to choose
  expect(await page.locator('[data-wire]:visible').evaluateAll((all) => all.map((e) => (e as HTMLElement).dataset.wire))).toEqual(wires(stages));
  await expect(page.locator('.card:visible svg')).toHaveCount(wires(stages).length);
  expect(await page.locator('.stage [data-fill]:visible').evaluateAll((all) => all.map((e) => (e as HTMLElement).dataset.fill))).toEqual(fields(stages).map((field) => field.id));
  for (const stage of stages) for (const text of [...stage.before, ...stage.after]) for (const box of ['Done', 'Second person']) await expect(page.getByRole('checkbox', { name: `${box}: step ${stage.at}, ${text}`, exact: true }).locator('visible=true'), text).toHaveCount(1);
  expect(await page.locator('.list:visible').innerText()).not.toMatch(/grey block/i);
  expect(await wide(page)).toBeLessThanOrEqual(0);
  expect(await crowded(page.locator('.card:visible figure'))).toEqual([]);
  for (const end of await page.locator('[data-end]:visible').all()) { // the two boxes of an end are on one line, beside its words
    const [one, two] = await end.locator('.tick').evaluateAll((all) => all.map((e) => e.getBoundingClientRect().toJSON() as DOMRect));
    expect(one!.y).toBe(two!.y);
    expect(Math.min(one!.height, two!.height)).toBeGreaterThanOrEqual(44);
  }
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/list-${name}-${project.name}.png`, fullPage: true });
  const pdf = (await page.pdf({ format: 'A4', ...(process.env.SHOTS ? { path: `${process.env.SHOTS}/list-${name}.pdf` } : {}) })).toString('latin1');
  expect(pdf.match(/\/Type\s*\/Page\b/g)!.length).toBeLessThanOrEqual(sheets);
  await page.emulateMedia({ media: 'print' });
  await expect(page.locator('.list:visible')).toHaveCount(1);
});

test('the checklists have each value of the guides, the meter point of step 4, and a tick for the own fuse of each driver', () => {
  const measured = motorTest.steps.flatMap((step) => ('measure' in step ? step.measure.map((field) => field.id) : []));
  const there = [wheels, connections.checklists.table_tests].flatMap((stages) => fields(stages).map((field) => field.id));
  expect(new Set(there)).toEqual(new Set(measured));
  expect(wheels.find((stage) => stage.at === '4')!.fields.map((field) => field.id)).toContain('driver_meter_point');
  expect(connections.checklists.table_tests.find((stage) => stage.at === '10a')!.before).toContain('Each driver: its own fuse.');
});

test('a tick and a number stay until somebody empties the list', async ({ page }) => {
  await page.goto(path);
  await page.locator('[data-fill="supply_v"]:visible').fill('24.1');
  const id = connections.table.find((wire) => wire.id === 'T1')!.rows[0]!.id, tick = page.locator(`[data-tick="${id}-pulled"]:visible`);
  await tick.check();
  await page.goto('start-here/connections/'); // the full list has only the robot now: the tick waits on this one
  await page.goto(path);
  await expect(tick).toBeChecked();
  await expect(page.locator('[data-fill="supply_v"]:visible')).toHaveValue('24.1');
  page.on('dialog', (dialog) => void dialog.accept());
  await page.locator('[data-clear-list]').click();
  await page.reload();
  await expect(page.locator('[data-fill="supply_v"]:visible')).toHaveValue('');
  await expect(page.locator('[data-tick]:checked')).toHaveCount(0);
});

test('a tick from before the three parts never shows on another check', async ({ page }) => {
  await page.goto(path);
  await page.evaluate(() => { for (const at of ['0b', '0c', '1', '3a', '3b', '3c', '3d', '4']) for (const when of ['before', 'after', 'after1']) for (const box of ['done', 'second']) for (const way of ['studs', 'blocks']) localStorage.setItem(`oniri-connections:first-${way}-${at}-${when}-${box}`, '1'); });
  await page.reload();
  await expect(page.locator('[data-tick]:checked')).toHaveCount(0);
});

test('without JavaScript the list is there', async ({ browser, baseURL }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, baseURL: baseURL!, viewport: { width: 320, height: 640 } }), page = await context.newPage();
  await page.goto(path);
  await expect(page.locator('.list:visible')).toHaveCount(1);
  await expect(page.locator('[data-wire]')).toHaveCount(wires(wheels).length);
  for (const each of [path, last]) {
    await page.goto(each);
    expect(await wide(page)).toBeLessThanOrEqual(0);
  }
  await context.close();
});
