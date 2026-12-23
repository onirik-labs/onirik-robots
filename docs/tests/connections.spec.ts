// The page "Check every connection": a person ticks each wire end before the power comes on, so no wire may be missing, and no picture unreadable.
import cables from '../src/data/wiring.json' with { type: 'json' };
import connections from '../src/data/connections.json' with { type: 'json' };
import motorTest from '../src/data/motor-test.json' with { type: 'json' };
import wiringTutorial from '../src/data/wiring-tutorial.json' with { type: 'json' };
import type { Page } from '@playwright/test';
import { crowded, expect, test } from './site.ts';

const path = 'start-here/connections/', all = connections.robot, ends = all.flatMap((wire) => wire.rows); // the wires of the table are in the lists of its guides
const wide = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
const shoot = async (page: Page, name: string) => { if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }); };

test('every wire has its picture, and every wire end its row with two boxes', async ({ page }, { project }) => {
  await page.goto(path);
  await expect(page.locator('.connection:visible')).toHaveCount(all.length); // one table for everybody: nothing to choose
  await expect(page.locator('main')).not.toContainText(/grey block/i);
  for (const { part } of connections.table_free) await expect(page.locator('main')).toContainText(part); // what stays free on the table is said once, here
  await expect(page.locator('.connection svg')).toHaveCount(all.length);
  await expect(page.locator('[data-end]')).toHaveCount(ends.length);
  await expect(page.locator('[data-tick]')).toHaveCount(2 * ends.length);
  for (const { id } of cables.cables) expect(connections.robot.some((wire) => wire.cable === id), id).toBe(true);
  for (const wire of all) {
    const box = page.locator(`[id="connection-${wire.id}"]`), text = (await box.locator('tbody').textContent())!;
    for (const row of wire.rows) for (const word of [row.part, row.terminal, row.fit, wire.colour, wire.size]) expect(text, wire.id).toContain(word);
    if ('open' in wire) expect(await box.locator('svg').textContent(), wire.id).toContain(wire.open);
  }
  expect(await wide(page)).toBeLessThanOrEqual(0);
  expect(await crowded(page.locator('.connection figure'))).toEqual([]);
  await shoot(page, `connections-${project.name}`);
});

test('a tick stays after a reload, until somebody takes all of them off', async ({ page }) => {
  await page.goto(path);
  const first = page.locator('[data-tick]').first();
  await first.check();
  await expect(page.locator('[data-count]')).toContainText('1 of');
  await page.reload();
  await expect(first).toBeChecked();
  await expect(page.locator('[data-tick]:checked')).toHaveCount(1);
  page.on('dialog', (dialog) => void dialog.accept());
  await page.locator('[data-clear-list]').click();
  await page.reload();
  await expect(page.locator('[data-tick]:checked')).toHaveCount(0);
});

test('a step shows each wire that it connects', async ({ page }) => {
  for (const [path, on] of [['motor-test', 'motor_test'], ['table-tests', 'table_tests']]) {
    await page.goto(`start-here/${path}/`);
    for (const step of motorTest.steps.filter((s) => s.page === on)) {
      const id = `step-${step.at}`;
      await expect(page.locator(`[id="${id}"] .wire svg`), id).toHaveCount(connections.table.filter((wire) => wire.steps.includes(step.id)).length);
    }
  }
  await page.goto('start-here/wire-v0/');
  for (const step of wiringTutorial.steps) if ('cable' in step) await expect(page.locator(`[id="step-${step.at}"] .wire svg`), step.at).toHaveCount(connections.robot.filter((wire) => wire.cable === (step.cable as { id: string }).id).length);
});

test('a small phone and paper', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto(path);
  expect(await wide(page)).toBeLessThanOrEqual(0);
  const box = (await page.locator('.tick label').first().boundingBox())!;
  expect(box.height).toBeGreaterThanOrEqual(40);
  await page.emulateMedia({ media: 'print' });
  await expect(page.locator('[data-tools]')).toBeHidden();
  await expect(page.locator('[data-tick]').last()).toBeVisible();
  if (process.env.SHOTS) await page.pdf({ format: 'A4', path: `${process.env.SHOTS}/connections.pdf` });
});
