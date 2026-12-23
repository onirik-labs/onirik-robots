// The pages about building the robot: readable drawings, links that lead to the part, and boxes that stay ticked.
import build from '../src/data/build.json' with { type: 'json' };
import tutorial from '../src/data/build-tutorial.json' with { type: 'json' };
import cablesTutorial from '../src/data/wiring-tutorial.json' with { type: 'json' };
import parts from '../src/data/parts.json' with { type: 'json' };
import bom from '../src/data/bom.json' with { type: 'json' };
import wiring from '../src/data/wiring.json' with { type: 'json' };
import type { Page } from '@playwright/test';
import { crowded, expect, test } from './site.ts';

const of = (page: string) => ({ ...tutorial, steps: tutorial.steps.filter((step) => step.page === page) }), chassis = of('build'), fitted = of('fit_parts');
const guide = 'start-here/build-v0/', fit = 'start-here/fit-parts/', notes = 'reference/build-notes/', wire = 'start-here/wire-v0/', wireNotes = 'reference/wiring-notes/', power = 'start-here/first-power/';
const shown = (page: Page) => page.locator('[data-step]:visible');
const wide = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
/** Pictures to look at: SHOTS=<folder> npx playwright test build */
const shoot = async (page: Page, name: string) => { if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }); };

for (const [path, data, name] of [[guide, chassis, 'build'], [fit, fitted, 'fit'], ['start-here/fit-battery/', of('fit_battery'), 'battery'], [wire, cablesTutorial, 'wire']] as const) test(`one short step at a time, each with its pictures: ${path}`, async ({ page }, { project }) => {
  test.slow();
  await page.goto(path);
  for (const [index, step] of (data.steps as typeof cablesTutorial.steps).entries()) {
    const open = shown(page);
    await expect(open).toHaveId(`step-${step.at}`);
    await expect(open.locator('h2')).toContainText(step.title);
    for (const text of 'warn' in step ? step.warn : []) await expect(open).toContainText(text.replace(/[*`]/g, ''));
    await expect(open.locator('.do li')).toHaveCount(step.do.length);
    await expect(open.locator('.row figure')).toHaveCount(step.frames.length);
    await expect(open.locator('.ends figure')).toHaveCount('ends' in step ? 2 : 0); // both ends of the cable, close up
    await expect(open.locator('.pair figure:visible')).toHaveCount('danger' in step ? 2 : 0); // never folded away
    expect(await wide(page), step.at).toBeLessThanOrEqual(0);
    expect(await crowded(open.locator('figure.picture')), step.at).toEqual([]);
    for (const word of await open.locator('figure.picture text').all()) expect((await word.boundingBox())!.height, step.at).toBeGreaterThan(11);
    await shoot(page, `${name}-${project.name}-${String(index).padStart(2, '0')}-step-${step.at}`);
    if (index < data.steps.length - 1) await page.locator('[data-next]').click(); // not gated: the battery stays off
  }
});

test('the caster step asks for the measure and shows what nobody knows', async ({ page }) => {
  await page.goto(`${guide}#step-7`);
  const open = shown(page);
  await expect(open.locator('.unknown')).toContainText('Not decided yet');
  await expect(open.locator('[data-number]')).toHaveCount(tutorial.steps.find((s) => s.id === 'caster_measure')!.measure!.length);
  await expect(open).toContainText('farthest');
});

for (const [path, data, trade] of [[fit, fitted, 'Electrician'], [wire, cablesTutorial, 'Software']] as const) test(`a filter shows the steps of one trade, and keeps every step with danger: ${path}`, async ({ page }) => {
  await page.goto(path);
  await page.locator(`[data-trade-choice="${trade}"]`).click();
  const kept = (data.steps as typeof cablesTutorial.steps).filter((s) => s.who.includes(trade) || 'danger' in s || 'power' in s);
  await page.locator('[data-top] summary').click();
  await expect(page.locator('[data-top] li:visible')).toHaveCount(kept.length);
  await expect(page.locator('[data-top] li:visible').first()).toContainText(kept[0]!.title); // a step with danger stays
  await page.reload();
  await expect(page.locator(`[data-trade-choice="${trade}"]`)).toHaveAttribute('aria-pressed', 'true');
  await page.locator('[data-trade-choice=""]').click();
  await page.locator('[data-top] summary').click();
  await expect(page.locator('[data-top] li:visible')).toHaveCount(data.steps.length);
});

test('without JavaScript every step of the guide is there, and a small phone fits', async ({ browser, baseURL }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, baseURL: baseURL! }), page = await context.newPage();
  await page.goto(guide);
  await expect(shown(page)).toHaveCount(chassis.steps.length);
  await expect(page.locator('[data-es]:visible, [data-langs]:visible')).toHaveCount(0); // English only, and no buttons that do nothing
  await page.setViewportSize({ width: 320, height: 640 });
  expect(await wide(page)).toBeLessThanOrEqual(0);
  await context.close();
});

test('the steps can be read in Spanish, with the note that nobody has checked it, and English comes back', async ({ page }, { project }) => {
  const first = cablesTutorial.steps[1]!;
  await page.goto(`${wire}#step-${first.at}`);
  const title = page.locator(`#title-${first.at}`); // innerText: the hidden language does not count
  await expect(title).toContainText(first.title, { useInnerText: true });
  await page.locator('[data-lang="es"]').click();
  await expect(title).toContainText(first.es.title, { useInnerText: true });
  await expect(title).not.toContainText(first.title, { useInnerText: true });
  await expect(page.locator('.unchecked')).toBeVisible();
  const second = cablesTutorial.steps[2]!;
  await expect(page.locator('[data-next]')).toHaveText(`Next: ${second.at} ${second.es.title}`); // Next names the step in the same language
  await expect(page.locator(`#step-${first.at} .do li`).first()).toContainText(first.es.do[0]!, { useInnerText: true });
  await shoot(page, `spanish-${project.name}-wire-${first.at}`);
  await page.reload(); // the choice stays, and goes for every tutorial
  await expect(page.locator(`#title-${first.at}`)).toContainText(first.es.title, { useInnerText: true });
  await page.goto(`${guide}#step-${tutorial.steps[2]!.at}`);
  await expect(page.locator(`#title-${tutorial.steps[2]!.at}`)).toContainText(tutorial.steps[2]!.es.title, { useInnerText: true });
  await page.locator('[data-lang="en"]').click();
  await expect(page.locator(`#title-${tutorial.steps[2]!.at}`)).toContainText(tutorial.steps[2]!.title, { useInnerText: true });
  await expect(page.locator(`#title-${tutorial.steps[2]!.at}`)).not.toContainText(tutorial.steps[2]!.es.title, { useInnerText: true });
  await expect(page.locator('.unchecked')).toBeHidden();
});

for (const [path, drawings] of [[notes, build.drawings], [wireNotes, wiring.drawings]] as const) test(`no words on a drawing lie on each other or cross its border: ${path}`, async ({ page }) => {
  await page.goto(path);
  await page.evaluate(() => document.fonts.ready);
  expect(await page.locator('.drawing').count()).toBe(drawings.length);
  expect(await crowded(page.locator('.drawing'))).toEqual([]);
});

test('every link of the build notes leads to the thing that it names', async ({ page }) => {
  await page.goto(notes);
  const links = await page.locator('main a[href]').evaluateAll((all) => all.map((a) => (a as HTMLAnchorElement).href));
  const asked = links.map((href) => new URL(href)).filter((url) => url.searchParams.has('part'));
  const known = new Map(parts.parts.map((p) => [p.id, p.module]));
  expect(asked.length).toBeGreaterThan(30);
  for (const { searchParams } of asked) {
    const id = searchParams.get('part')!;
    expect([...known.keys()]).toContain(id);
    expect(searchParams.get('config')).toBe(known.get(id) ? `v0-${known.get(id)}` : null);
  }
  for (const { hash } of links.map((href) => new URL(href)).filter((url) => url.pathname.endsWith(notes) && url.hash)) await expect(page.locator(`[id="${hash.slice(1)}"]`)).toHaveCount(1);
  const steps = links.map((href) => new URL(href)).filter((url) => /^#step-\d/.test(url.hash)).map((url) => url.pathname.split('/start-here/')[1] + url.hash);
  const pages: Record<string, string> = { build: 'build-v0/', fit_parts: 'fit-parts/', fit_battery: 'fit-battery/' };
  expect(steps).toEqual(tutorial.steps.map((s) => `${pages[s.page]}#step-${s.at}`)); // each step once, on the page that has it
  const rows = links.map((href) => new URL(href)).filter((url) => url.pathname.endsWith('reference/bom/') && url.hash).map((url) => url.hash.slice(1));
  expect([...new Set(rows)].sort()).toEqual(bom.rows.map((r) => r.id).sort()); // every row has a step
  await page.goto('reference/bom/');
  for (const id of rows) await expect(page.locator(`tr[id="${id}"]`)).toHaveCount(1);
});

test('the build notes fit the window, and a drawing scrolls on its own', async ({ page }, { project }) => {
  await page.goto(notes);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  const sheet = page.locator('#drawing-frame .sheet'), smallest = await sheet.locator('text').first().evaluate((e) => (e as SVGTextElement).getBoundingClientRect().height);
  expect(smallest).toBeGreaterThan(11);
  if (project.name === 'phone') expect(await sheet.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeGreaterThan(100);
});

test('the wiring pages have every rule, cable, setting and check', async ({ page }) => {
  const plain = (text: string) => text.replace(/[*`]/g, '');
  for (const path of [wire, wireNotes, power]) {
    await page.goto(path);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
    const main = await page.locator('main').innerText();
    if (path !== wireNotes) for (const rule of wiring.safety.before) expect(main).toContain(plain(rule)); // in full where people wire and switch on; the notes link there
    if (path === power) {
      for (const rule of wiring.safety.driving) expect(main).toContain(plain(rule));
      for (const test of wiring.first_power) for (const check of test.checks) expect(main).toContain(plain(check.expect));
      await expect(page.locator('.power li')).toHaveCount(wiring.first_power.flatMap((t) => t.checks).length);
    } else if (path === wire) {
      for (const cable of wiring.cables) await expect(page.locator(`#cable-${cable.id}`)).toHaveCount(1); // every cable has its step
    } else {
      await expect(page.locator('main a[href$="/start-here/wire-v0/"]').first()).toBeVisible(); // the cables and the safety rules are on that page
      for (const { name } of wiring.settings) {
        const row = page.getByRole('row', { name }), box = (await row.locator('td').last().boundingBox())!;
        expect(box.x + box.width).toBeLessThanOrEqual(page.viewportSize()!.width); // the reason is not cut off on a phone
      }
      await expect(page.getByRole('row', { name: 'Motor driver, right On' })).toHaveCount(1);
      await expect(page.getByRole('row', { name: 'Motor driver, left Off' })).toHaveCount(1);
    }
    for (const href of await page.locator('main a[href^="../"]').evaluateAll((all) => all.map((a) => (a as HTMLAnchorElement).href))) expect((await page.request.get(href)).ok()).toBe(true);
  }
});

test('the circuit of today has no precharge relay', async ({ page }) => {
  // The robot has no relay (owner, 2026-12-21), so the precharge design and its page are gone
  for (const path of ['start-here/connections/', 'start-here/first-wheel/', wire]) {
    await page.goto(path);
    await expect(page.locator('main')).not.toContainText('K2');
  }
});
