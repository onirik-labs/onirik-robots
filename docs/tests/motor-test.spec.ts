// The pages "Wheels on the table" and "Last tests on the table": a person follows them beside a wheel that turns, so no step may be skipped, cut off or unreadable.
import motorTest from '../src/data/motor-test.json' with { type: 'json' };
import type { Page } from '@playwright/test';
import { crowded, expect, test } from './site.ts';

const path = 'start-here/motor-test/';
const of = (page: string) => motorTest.steps.filter((step) => step.page === page), steps = of('motor_test');
const last = of('table_tests');
/** Part 2, and the page after it. One way for everybody: each driver has its own fuse (owner, 2026-12-17). */
const RUNS: [string, string, typeof steps, string][] = [[path, 'wheels', steps, 'Each driver has its own +V screw, its own fuse and its own -V screw'], ['start-here/table-tests/', 'last', last, 'Both drivers get power together, each with its own fuse']]; // the draft notices are gone: both tests were done (owner, 2026-12-21)
const idOf = (step: (typeof steps)[number]) => `step-${step.at}`;
const shown = (page: Page) => page.locator('[data-step]:visible');
const next = (page: Page) => page.locator('[data-next]');
const wide = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
/** Pictures to look at: SHOTS=<folder> npx playwright test motor-test */
const shoot = async (page: Page, name: string) => { if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }); };

for (const [path, name, steps, notice] of RUNS) test(`all steps, one after the other: ${name}`, async ({ page }, { project }) => {
  test.slow();
  await page.goto(path);
  await expect(page.locator('main')).toContainText(notice);
  for (const [index, step] of steps.entries()) {
    const open = shown(page);
    await expect(open).toHaveCount(1);
    await expect(open).toHaveId(idOf(step));
    await expect(open.locator('h2[id^="title-"]')).toContainText(step.title); // not a heading of the end of the page, which shows with the last step
    for (const text of 'warn' in step ? step.warn : []) await expect(open).toContainText(text.replace(/[*`]/g, ''));
    // a step that can break something shows right and wrong, never folded away
    await expect(open.locator('.pair figure:visible')).toHaveCount('danger' in step ? 2 : 0);
    // what the picture does not say, then the limit. No box: what a person writes down is in the checklist
    await expect(open.locator('p.line')).toHaveCount(step.do.length);
    // the parts, the wires and the other checks are one tap away: all of them, and closed at first
    const folds = open.locator('details.fold');
    await expect(open.locator('details.fold[open]')).toHaveCount(0);
    await expect(folds.locator('.parts li')).toHaveCount(step.need.length);
    for (const text of 'notes' in step ? step.notes : []) await expect(folds.filter({ hasText: 'Check these too' })).toContainText(text);
    const said = await open.evaluate((e) => { const copy = e.cloneNode(true) as HTMLElement; for (const x of copy.querySelectorAll('svg, details > :not(summary), [hidden], .intro, .again, .credit, [lang="es"]')) x.remove(); return copy.textContent!.trim().split(/\s+/).length; });
    expect(said, `${step.at}: too many words to read before the work`).toBeLessThanOrEqual(110);
    await expect(open.locator('p.limit')).toContainText(`Go on only if: ${step.done}`, { useInnerText: true }); // the Spanish is beside it, hidden
    await expect(open.locator('details.meter')).toHaveCount(step.need.some((thing) => thing.thing === 'meter') ? 1 : 0);
    await expect(open.locator('ol.do, fieldset, input')).toHaveCount(0);
    for (const name of ['Do this', 'Write down']) await expect(open.getByText(name, { exact: true })).toHaveCount(0);
    const order = await open.evaluate((e) => ['header', 'figure.picture', 'ul.warn', 'p.line', 'p.limit', 'div.folds'].map((name) => e.querySelector(name)?.getBoundingClientRect()).flatMap((box) => (box ? [box.top + scrollY] : [])));
    if (project.name === 'phone') expect(order, step.at).toEqual(order.toSorted((a, b) => a - b)); // the same order on every step, also the first, which has the intro of the page
    await expect(page.locator('[data-cut]')).toBeVisible({ visible: 'power' in step });
    expect(await wide(page), step.at).toBeLessThanOrEqual(0);
    for (const summary of await folds.locator('summary').all()) await summary.click(); // open, for the size of the words in the wires
    expect(await wide(page), step.at).toBeLessThanOrEqual(0);
    const picture = await open.locator('figure[id^="picture-"] svg').first().boundingBox(), words = open.locator('figure.picture text');
    expect(picture!.width, step.at).toBeGreaterThan(project.name === 'phone' ? 330 : 400);
    for (const word of await words.all()) expect((await word.boundingBox())!.height, step.at).toBeGreaterThan(11);
    expect(await crowded(open.locator('figure.picture')), step.at).toEqual([]);
    for (const button of [next(page), page.locator('[data-back]')]) expect((await button.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    await shoot(page, `${name}-${project.name}-${String(index).padStart(2, '0')}-step-${step.at}`);
    if (index === steps.length - 1) break;
    await next(page).click(); // nothing stops Next
  }
  await expect(next(page)).toBeDisabled();
  await page.locator('[data-back]').click();
  await expect(shown(page)).toHaveId(idOf(steps.at(-2)!));
});

test('the photos of other people have their source and their licence', async ({ page }) => {
  await page.goto(`${path}#step-0a`);
  const photos = shown(page).locator('.photos');
  test.skip((await photos.count()) === 0, 'the photos are not in git');
  await photos.locator('.credit summary').click(); // folded, so that the step stays short; open on paper
  for (const link of ['https://learn.sparkfun.com/tutorials/working-with-wire', 'https://creativecommons.org/licenses/by-sa/4.0/', 'https://commons.wikimedia.org/wiki/File:Wire_ferrule_crimped.jpg', 'https://creativecommons.org/licenses/by-sa/3.0/'])
    await expect(photos.locator(`.credit a[href="${link}"]`)).toBeVisible();
  await expect(photos.locator('.credit')).toContainText('Changed');
});

test('one way for everybody: the first step at once, counted among the steps of the page, and old links still open a step', async ({ page }) => {
  await page.goto(path);
  await expect(shown(page)).toHaveId(idOf(steps[0]!));
  for (const part of ['[data-bar]', '[data-top]']) await expect(page.locator(part)).toBeVisible();
  await expect(page.locator('[data-where]')).toHaveText(`Step ${steps[0]!.at} · 1 of ${steps.length}`);
  await expect(page.locator('[data-to]')).toHaveCount(steps.length);
  await expect(page.locator('main')).toContainText('Each driver has its own +V screw, its own fuse and its own -V screw.');
  await expect(page.locator('main')).not.toContainText(/grey block/i);
  await page.goto(`${path}#step-3a-blocks`); // the address of a step of the blocks, which are gone: the step with its number
  await page.reload();
  await expect(shown(page)).toHaveId('step-3a');
  await page.goto(`${path}#step-0d`); // the step of the blocks itself is gone: the first step
  await page.reload();
  await expect(shown(page)).toHaveId(idOf(steps[0]!));
  await page.goto(`${path}#step-10a`); // a step of 3.1 goes on to its page
  await expect(page).toHaveURL(/table-tests\/#step-10a$/);
  await expect(shown(page)).toHaveId('step-10a');
});

test('Next works without a tick, and a link opens any step', async ({ page }) => {
  await page.goto(path);
  await next(page).click();
  await expect(shown(page)).toHaveId(`step-${steps[1]!.at}`);
  await page.goto(`${path}#step-6`);
  await expect(shown(page)).toHaveId('step-6');
  await expect(shown(page).locator('.done')).toHaveCount(0); // no "Done when" box on the page
  await page.keyboard.press('ArrowRight');
  await expect(shown(page)).not.toHaveId('step-6');
});

test('the GUI or odrivetool: each in a fold-out of its own, with commands to copy', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.goto(`${path}#step-5b`);
  const gui = shown(page).locator('details[data-of="gui"]'), tool = shown(page).locator('details[data-of="odrivetool"]');
  await expect(shown(page).getByRole('table')).toBeHidden(); // closed at first: the step stays short (audit B8)
  await gui.locator('summary').click();
  await expect(gui.getByRole('table')).toBeVisible();
  await expect(gui).toContainText('26.5 V');
  await tool.locator('summary').click();
  await tool.getByRole('button', { name: 'Copy' }).first().click();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(motorTest.code.settings);
  await page.goto(`${path}#step-7`);
  await expect(shown(page).locator('details[data-of="odrivetool"] .piece')).toHaveCount(motorTest.code.turn.split('\n').length); // one button for each line: all at once would not wait for the wheel
  await expect(shown(page).locator('details[data-of="gui"]')).not.toHaveAttribute('open');
  const exact = shown(page).locator('details', { has: page.locator('summary', { hasText: /^Commands$/ }) }); // the 2 exact turns: closed at first, and also line by line
  await expect(exact).not.toHaveAttribute('open');
  await expect(exact.locator('.piece')).toHaveCount(motorTest.code.two_turns.split('\n').length);
});

for (const [path, name, steps] of RUNS) test(`a small phone and paper: ${name}`, async ({ page }) => {
  test.slow();
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto(path);
  for (const { at } of steps) {
    await page.goto(`${path}#step-${at}`);
    expect(await wide(page), at).toBeLessThanOrEqual(0);
    await page.locator('[data-next]').scrollIntoViewIfNeeded();
  }
  await shoot(page, `small-${name}`);
  const pdf = (await page.pdf({ format: 'A4' })).toString('latin1');
  if (process.env.SHOTS) await page.pdf({ format: 'A4', path: `${process.env.SHOTS}/${name}.pdf` });
  expect(pdf.match(/\/Type\s*\/Page\b/g)!.length).toBe(steps.length); // one page for each step
});

for (const [path, , list] of RUNS) test(`without JavaScript every step is there: ${path}`, async ({ browser, baseURL }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, baseURL: baseURL! }), page = await context.newPage();
  await page.goto(path);
  await expect(shown(page)).toHaveCount(list.length);
  if (list.some((step) => 'ways' in step)) for (const way of ['With the GUI', 'With odrivetool']) await expect(page.locator('summary', { hasText: way }).first()).toBeVisible();
  await expect(page.locator('[data-bar]')).toBeHidden();
  await context.close();
});
