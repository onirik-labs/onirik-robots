// The build in three parts: a person must see at a glance what comes first, and an old link must still open its step.
import build from '../src/data/build-tutorial.json' with { type: 'json' };
import motorTest from '../src/data/motor-test.json' with { type: 'json' };
import type { Page } from '@playwright/test';
import { expect, test } from './site.ts';

const start = 'start-here/build-robot/';
// Parts 1 and 2 have one guide each: a link of their own, no group (audit C14). Part 3 is a group
const MENU = [
  ['1. Build the chassis'],
  ['2. Wheels on the table'],
  ['Part 3: Electrics in the robot', ['3.1 Last tests on the table', '3.2 Fit the parts', '3.3 Wire Onirik V0', '3.4 Fit the battery', '3.5 First power']],
] as const;
const GUIDES = MENU.flatMap((entry) => (entry.length === 1 ? [entry[0]] : entry[1]));
// Where each step was before the three parts, and where it is now. Links to the old places are in messages, on paper and in issues: never take one out.
// Step 0d is the only exception: it was for the grey blocks, and the step itself is gone (owner, 2026-12-17).
// So are the steps of the stop circuit, which the robot as built does not have (owner, 2026-12-21): build 26 (the stop button),
// table 10d and 11a (the timer and the relay), wiring W7 and W8 (ES1, ES2). 11b is still the last step of the table.
// The fourth is the number of the step now, if it changed: the wiring steps are W0 to W17 since 2026-12-17
const OLD: [string, string, string, string?][] = [
  ...['1', '2', '3', '3a', '4', '5', '6', '7', '8', '9', '10', '11', '12', '13', '14'].map((at) => ['build-v0', at, 'build-v0'] as [string, string, string]),
  ...['15', '16', '17', '18', '19', '20', '21', '22', '23', '24', '25', '27'].map((at) => ['build-v0', at, 'fit-parts'] as [string, string, string]),
  ...['28', '29'].map((at) => ['build-v0', at, 'fit-battery'] as [string, string, string]),
  ...['0', '0a', '0b', '0c', '1', '2', '3a', '3b', '3c', '3d', '4', '5a', '5b', '6', '7', '8', '9'].map((at) => ['motor-test', at, 'motor-test'] as [string, string, string]),
  ...['10a', '10b', '10c', '11b'].map((at) => ['motor-test', at, 'table-tests'] as [string, string, string]),
  ...Array.from({ length: 18 }, (_, at) => ['wire-v0', String(at), 'wire-v0', `W${at}`] as [string, string, string, string]).filter(([, at]) => at !== '7' && at !== '8'),
];
const wide = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
const shoot = async (page: Page, name: string, fullPage = true) => { if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage }); };

test('the start page says what is in each part, what it needs and when it ends, and leads to each guide', async ({ page }, { project }) => {
  await page.goto(start);
  const main = page.locator('main');
  for (const name of ['1. Chassis', '2. Wheels on the table', '3. Electrics in the robot']) await expect(main.getByRole('heading', { name, level: 2 })).toHaveCount(1);
  await expect(main.getByText('You need:')).toHaveCount(3);
  await expect(main.getByText(/^Ends/)).toHaveCount(3);
  await expect(main).toContainText('Parts 1 and 2 do not wait for each other');
  await expect(main).toContainText('the robot drives');
  for (const name of GUIDES) await expect(main.getByRole('link', { name, exact: true }).first()).toBeVisible();
  // the checklist of each part that has one, beside it (audit C16)
  for (const list of ['first-wheel/', 'table-tests-checklist/', 'connections/#the-robot']) await expect(main.locator(`a[href$="../${list}"]`)).toHaveCount(1);
  // the finished robot, and the three parts at a glance: 1 and 2 side by side, then 3 (audit A24)
  await expect(main.getByRole('img', { name: 'Line drawing of the finished Onirik V0' })).toBeVisible();
  const flow = main.getByRole('list', { name: 'The four parts, in order' });
  const boxes = await Promise.all(['1. Chassis', '2. Wheels on the table', '3. Electrics in the robot'].map((name) => flow.getByRole('link', { name: new RegExp(`^${name}`) }).boundingBox()));
  expect(boxes[0]!.y).toBeCloseTo(boxes[1]!.y, 0);
  expect(boxes[2]!.y).toBeGreaterThan(boxes[0]!.y + boxes[0]!.height);
  expect(await wide(page)).toBeLessThanOrEqual(0);
  await shoot(page, `start-${project.name}`);
});

test('the menu has the three parts in order, with their guides only, and hardware apart from software', async ({ page }, { project }) => {
  await page.goto(start);
  const menu = page.getByRole('button', { name: 'Menu' });
  if (await menu.isVisible()) await menu.click();
  const nav = page.getByRole('navigation', { name: 'Documentation' });
  // each entry at the top: a link alone, or a group with its links
  const top = await nav.locator('ul.top-level > li').evaluateAll((all) => all.map((li) => {
    const group = li.querySelector('details');
    return group ? [group.querySelector('summary')!.textContent!.trim(), [...group.querySelectorAll('a')].map((a) => a.textContent!.trim())] : [li.querySelector('a')!.textContent!.trim()];
  }));
  // What runs today comes first, then the start of the build, its three parts, and the drive that ends it
  expect(top.slice(0, 2)).toEqual([['What the robot is today'], ['Build Onirik V0: start here']]);
  expect(top.slice(2, 5)).toEqual(MENU);
  expect(top[5]).toEqual(['4. Drive the robot']);
  const groups = top.filter((entry) => entry.length === 2).map(([name]) => name);
  expect(groups).toContain('Hardware reference');
  expect(groups).toContain('Software reference');
  expect(groups).not.toContain('Reference');
  const all = await nav.locator('a').evaluateAll((links) => links.map((a) => a.textContent!.trim()));
  for (const name of ['Wheels on the table: checklist', 'Last tests on the table: checklist']) expect(all).not.toContain(name);
  expect(all).not.toContain('Check every connection');
  // No empty group, and no page that only says what is not built: the one placeholder is the browser simulation (owner, 2026-12-21)
  for (const entry of top) if (entry.length === 2) expect(entry[1].length, entry[0]).toBeGreaterThan(0);
  expect(groups).not.toContain('Guides');
  expect(all).not.toContain('Precharge design, for later');
  await shoot(page, `menu-${project.name}`, false);
});

test('the checklists are links of their guides, and the search still finds them', async ({ page, request }) => {
  for (const [guide, list] of [['motor-test', 'first-wheel/'], ['table-tests', 'table-tests-checklist/'], ['wire-v0', 'connections/#the-robot']]) {
    await page.goto(`start-here/${guide}/`);
    await expect(page.locator(`main a[href$="../${list}"]`).first()).toBeVisible();
  }
  for (const path of ['first-wheel', 'table-tests-checklist', 'connections']) expect(await (await request.get(`start-here/${path}/`)).text()).toContain('data-pagefind-body');
});

test('every old link to a step opens that step', async ({ page }) => {
  test.slow();
  const ids = new Map([...build.steps.map((s) => [`build-v0 ${s.at}`, s.title]), ...motorTest.steps.map((s) => [`motor-test ${s.at}`, s.title])] as [string, string][]);
  for (const [from, at, to, now = at] of OLD) {
    await page.goto(start); // or only the hash would change
    await page.goto(`start-here/${from}/#step-${at}`);
    await expect(page, `${from} ${at}`).toHaveURL(new RegExp(`/start-here/${to}/#step-${at}$`));
    await expect(page.locator('[data-step]:visible'), `${from} ${at}`).toHaveId(`step-${now}`);
    // the title of the step, not a heading of the end of the page that shows with the last step (motor-test: What our wheels gave)
    if (ids.has(`${from} ${at}`)) await expect(page.locator('[data-step]:visible h2[id^="title-"]')).toContainText(ids.get(`${from} ${at}`)!);
  }
});

test('without JavaScript an old link shows where the step is now', async ({ browser, baseURL }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, baseURL: baseURL! }), page = await context.newPage();
  for (const [from, at, to] of OLD.filter(([from, , to]) => from !== to)) {
    await page.goto('about:blank');
    await page.goto(`start-here/${from}/#step-${at}`);
    const line = page.locator('[data-moved] p:visible');
    await expect(line).toHaveCount(1);
    await expect(line.getByRole('link')).toHaveAttribute('href', `/robot/start-here/${to}/#step-${at}`);
  }
  await page.goto('start-here/build-v0/');
  await expect(page.locator('[data-moved] p:visible')).toHaveCount(0);
  await context.close();
});

test('the old sections of the other pages are still there', async ({ page }) => {
  for (const [path, ids] of [
    ['first-power', ['safety-first', '1-on-the-table', '2-everything-off', '3-on-supports', '3-on-blocks', '6-wheels-in-the-air', '7-on-the-floor']], // 3-on-blocks: the old address of test 3, now on supports (2026-12-17); 4 and 5, the precharge and the relay, are gone (owner, 2026-12-21)
    ['connections', ['the-test-on-the-table', 'the-robot']], // ES1 and ES2, the stop circuit, are gone (owner, 2026-12-21); the wires B1 to B10 were the grey blocks, which are gone (owner, 2026-12-17); T1 to T41 are on the lists of the table guides
  ] as const) {
    await page.goto(`start-here/${path}/`);
    for (const id of ids) await expect(page.locator(`[id="${id}"]`), `${path}#${id}`).toHaveCount(1);
  }
});

test('part 3 ends with the first drive, after the wheels in the air', async ({ page }) => {
  await page.goto('start-here/first-power/');
  const titles = await page.locator('main h2').allTextContents(), at = (text: string) => titles.findIndex((title) => title.includes(text));
  expect(at('3. Wheels in the air')).toBeGreaterThan(-1);
  expect(at('3. Wheels in the air')).toBeLessThan(at('4. The first drive'));
  await expect(page.locator('main')).toContainText('The robot drives.');
});

test('every link to a step, on every page, opens a step that is there', async ({ page, request }) => {
  const pages = [start, ...['build-v0', 'motor-test', 'first-wheel', 'table-tests', 'table-tests-checklist', 'fit-parts', 'wire-v0', 'connections', 'fit-battery', 'first-power'].map((name) => `start-here/${name}/`), 'reference/build-notes/', 'reference/wiring-notes/', 'reference/bom/'];
  const there = new Map<string, string>();
  for (const path of pages) {
    await page.goto(path);
    for (const href of await page.locator('main a[href*="#"]').evaluateAll((all) => all.filter((a) => !a.closest('[data-moved]')).map((a) => (a as HTMLAnchorElement).href))) {
      const { origin, pathname, hash } = new URL(href);
      if (origin !== new URL(page.url()).origin || hash === '#_top') continue;
      if (!there.has(pathname)) there.set(pathname, await (await request.get(pathname)).text());
      const found = there.get(pathname)!.split(`id="${decodeURIComponent(hash.slice(1))}"`);
      expect(found.length - 1, `${path}: ${pathname}${hash}`).toBe(1);
      if (/^#step-W?\d/.test(hash)) expect(there.get(pathname), `${path}: ${pathname}${hash}`).toContain(`data-step="${hash.slice('#step-'.length).replace(/-blocks$/, '')}"`); // the step itself, not the line that says where it went
    }
  }
});
