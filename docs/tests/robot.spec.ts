// The robot page in a real browser: the 3D view is clicked and dragged where its parts are, and every number is compared with the data.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { gzipSync } from 'node:zlib';
import type { Page } from '@playwright/test';
import sharp from 'sharp';
import bom from '../src/data/bom.json' with { type: 'json' };
import configs from '../src/data/configs.json' with { type: 'json' };
import parts from '../src/data/parts.json' with { type: 'json' };
import robot from '../src/data/robot.json' with { type: 'json' };
import { cost, mass, price, quantity, statusLabel } from '../src/scripts/format.ts';
import { type Explorer, clickPart, open, pointOf, still, view } from './robot-view.ts';
import { expect, openGroups, test } from './site.ts';

const part = (id: string) => parts.parts.find((p) => p.id === id)!;
const config = (id: string) => configs.configs.find((c) => c.id === id)!;
const solid = (id: string) => config(id).parts.filter((p) => part(p).solid);
/** A pointer that rests before it lets go does not throw the robot on. The throw depends on milliseconds, so the angle would be another one each time. */
const rest = (page: Page) => page.waitForTimeout(150);

// Drawing without a graphics card is slow, so only the tests about movement let things move
test.use({ contextOptions: { reducedMotion: 'reduce' } });

test('the model replaces the drawing in the same place, with the parts of the base robot', async ({ page }) => {
  await page.addInitScript(() => {
    const seen = window as unknown as { jumps: number };
    seen.jumps = 0;
    new PerformanceObserver((list) => { for (const entry of list.getEntries()) seen.jumps += (entry as unknown as { value: number }).value; }).observe({ type: 'layout-shift', buffered: true });
  });
  await page.goto('');
  await expect(page.getByRole('img', { name: /Line drawing/ })).toBeVisible();
  const before = await page.locator('[data-view]').boundingBox();
  await open(page);
  expect(await page.locator('[data-view]').boundingBox()).toEqual(before);
  expect(await page.evaluate(() => (window as unknown as { jumps: number }).jumps)).toBeLessThan(0.01);
  expect((await view(page, 'visibleParts')).sort()).toEqual(solid(configs.default).sort());
  // The robot is the largest thing on the first screen
  const { width, height } = page.viewportSize()!;
  expect((before!.width * before!.height) / (width * height)).toBeGreaterThan(0.45);
});

test('a click on the left wheel shows its spec, its cost and its files', async ({ page }) => {
  await open(page);
  await clickPart(page, 'wheel_left');
  await expect(page).toHaveURL(/\?config=v0&part=wheel_left$/);
  const panel = page.getByRole('region', { name: part('wheel_left').name });
  for (const s of part('wheel_left').spec) await expect(panel.getByRole('row', { name: s.label })).toContainText(quantity(s));
  for (const id of part('wheel_left').bom) {
    const row = bom.rows.find((r) => r.id === id)!, line = panel.getByRole('listitem').filter({ hasText: row.part });
    await expect(line).toContainText(price(row.unit_price_eur, bom.currency));
    await expect(line).toContainText(row.price_status);
    if (row.link) await expect(line.getByRole('link', { name: row.supplier!, exact: true })).toHaveAttribute('href', row.link);
    expect(row.datasheets.length).toBeGreaterThan(0);
    for (const d of row.datasheets) await expect(line.getByRole('link', { name: d.label })).toHaveAttribute('href', d.url);
  }
  await expect(panel.getByRole('link', { name: 'STEP file' })).toHaveAttribute('href', `/robot/${part('wheel_left').files.step}`);
  await expect(panel.getByRole('link', { name: 'See its drawing' })).toHaveAttribute('href', '/robot/drawings/?config=v0&part=wheel_left');
  await panel.getByRole('button', { name: 'Close the part' }).click();
  await expect(panel).toBeHidden();
  await expect(page).toHaveURL(/\?config=v0$/);
});

test('the key facts link to the datasheets of the parts that we buy', async ({ page }) => {
  await page.goto('');
  for (const id of ['drive_type', 'battery', 'computer', 'lidar', 'camera']) {
    const spec = robot.specs.find((s) => s.id === id)!, fact = page.locator('.facts > div').filter({ hasText: spec.label }).filter({ hasText: quantity(spec) });
    expect(spec.datasheets.length).toBeGreaterThan(0);
    for (const d of spec.datasheets) await expect(fact.getByRole('link', { name: d.label, includeHidden: true })).toHaveAttribute('href', d.url); // a phone does not show them: the page of the specs has them
  }
});

// pointOf() asks the view itself where a part is, so the tests above cannot see it if the view picks a part behind another one.
// This test also looks at the picture: each system has its own colour, and the part that a click gives must have the colour that was under the pointer.
// It clicks one part of each system where the view says that part is, so it does not depend on where the parts happen to be on the page
test('a click picks the part that one sees under the pointer', async ({ page }) => {
  await open(page);
  const canvas = page.locator('canvas'), shown = await view(page, 'visibleParts');
  const { data, info } = await sharp(await page.screenshot({ scale: 'css' })).removeAlpha().raw().toBuffer({ resolveWithObject: true });
  const colour = (x: number, y: number) => [0, 1, 2].map((i) => data[(y * info.width + x) * 3 + i]);
  const systemOf = ([red, green, blue]: number[]) => {
    if (red < green && green < blue && blue - red > 24) return 'drive'; // a dark blue, so less of a colour than the others
    if (Math.max(red, green, blue) - Math.min(red, green, blue) < 40) return null; // grey: the frame, the ground, or a shadow on it
    return green > red ? 'power' : red > blue ? 'sensors' : 'compute';
  };
  // The light shades a small part, so its pixels differ; what counts is that none around the pointer has the colour of another system
  const systemAt = ({ x, y }: { x: number; y: number }) => {
    const around = new Set([-2, 0, 2].flatMap((dx) => [-2, 0, 2].map((dy) => systemOf(colour(x + dx, y + dy)))));
    return around.size === 1 ? [...around][0] : null; // else an edge between two systems
  };
  const seen: Record<string, string> = {}, wrong: string[] = [];
  for (const system of ['compute', 'drive', 'power', 'sensors']) {
    for (const id of shown.filter((p) => part(p).system === system)) {
      const point = await pointOf(page, id);
      if (!point) continue;
      const at = { x: Math.round(point.x), y: Math.round(point.y) };
      if (!(await page.evaluate(({ x, y }) => document.elementFromPoint(x, y)?.matches('canvas'), at))) continue; // a button is over it
      const under = systemAt(at);
      if (!under) continue; // too close to an edge to tell by the colour
      seen[system] = id;
      await page.mouse.click(at.x, at.y);
      const picked = await view(page, 'selected');
      if (!picked || part(picked).system !== under) wrong.push(`${at.x}, ${at.y} on ${id} has the colour of ${under}, and a click picks ${picked}`);
      await canvas.press('Escape');
      await still(page);
      break;
    }
  }
  expect(wrong).toEqual([]);
  expect(Object.keys(seen).sort(), JSON.stringify(seen)).toEqual(['compute', 'drive', 'power', 'sensors']);
});

test('Enter on the parts list does the same', async ({ page }) => {
  await open(page);
  await openGroups(page);
  const { name, spec, files } = part('wheel_left'), item = page.locator('details[data-part]', { hasText: name }).first();
  await item.locator('summary').focus();
  await page.keyboard.press('Enter');
  expect(await view(page, 'selected')).toBe('wheel_left');
  await expect(item.getByRole('row', { name: spec[0].label })).toContainText(quantity(spec[0]));
  await expect(item.getByRole('link', { name: 'STEP file' })).toHaveAttribute('href', `/robot/${files.step}`);
  await expect(page.getByRole('region', { name, exact: true }).getByText(quantity(spec[0]))).toBeAttached();
  // Another part closes this one, and the line that was pressed does not jump
  const other = page.locator(`details[data-part=battery] summary`);
  await other.focus();
  const before = (await other.boundingBox())!.y;
  await page.keyboard.press('Enter');
  await expect(item).not.toHaveAttribute('open');
  expect(Math.abs((await other.boundingBox())!.y - before)).toBeLessThan(2);
  await page.keyboard.press('Enter');
  expect(await view(page, 'selected')).toBeNull();
});

test('on a phone the parts list starts as one line for each group, and a chosen part opens its group', async ({ page }, { project }) => {
  await open(page);
  const groups = page.locator('details[data-group]:visible'), closed = project.name === 'phone';
  for (const group of await groups.all()) expect(await group.evaluate((g) => (g as HTMLDetailsElement).open)).toBe(!closed);
  await expect(page.locator('details[data-group]', { has: page.locator('details[data-part=battery]') }).locator('[data-count]')).toHaveText(/^\d+ parts$/);
  await open(page, '?part=battery');
  await expect(page.locator('details[data-part=battery] summary')).toBeVisible();
});

test('Escape in the parts list lets go of the part', async ({ page }) => {
  await open(page);
  await openGroups(page);
  const item = page.locator('details[data-part=wheel_left]'), summary = item.locator('summary');
  await summary.focus();
  await page.keyboard.press('Enter');
  expect(await view(page, 'selected')).toBe('wheel_left');
  await page.keyboard.press('Escape');
  expect(await view(page, 'selected')).toBeNull();
  await expect(page).toHaveURL(/\?config=v0$/);
  // From a link inside it too, and the keyboard stays where it was
  await page.keyboard.press('Enter');
  await item.getByRole('link', { name: 'STEP file' }).focus();
  await page.keyboard.press('Escape');
  expect(await view(page, 'selected')).toBeNull();
  await expect(summary).toBeFocused();
});

test('every part of the robot is in the list, and only those', async ({ page }) => {
  await page.goto('?config=v0');
  await openGroups(page);
  const names = page.locator('details[data-part]:visible summary');
  await expect(names).toHaveCount(config('v0').parts.length);
  expect(config('v0').parts.length).toBe(parts.parts.length);
});

test('the totals are those of the data, with a file, and nothing more than that', async ({ page }) => {
  await page.goto('');
  const totals = page.getByRole('region', { name: 'Modules' }), v0 = config('v0');
  for (const text of [v0.name, mass(v0.mass_kg), price(v0.cost.eur, configs.currency), ...Object.values(v0.dimensions_mm).map((n) => n.toLocaleString('en'))]) await expect(totals).toContainText(text);
  await expect(totals.getByRole('link')).toHaveText(['STEP file']); // the drawings are one click away, in the line below the bar
  await expect(totals.getByRole('link')).toHaveAttribute('href', `/robot/${v0.files.step}`);
  // The owner took these off the page. The table of downloads still says how many parts have no price
  await expect(totals).not.toContainText('no price yet');
  for (const text of ['An estimate is our best guess', 'The cost adds up', 'Planned modules', 'Add modules', 'not tested yet']) await expect(page.locator('body')).not.toContainText(text);
  await expect(page.getByRole('row').filter({ hasText: v0.name })).toContainText(`${v0.cost.unpriced} parts have no price yet`);
});

test('on a middle-sized window the facts of a part replace the modules until it is closed', async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await open(page, '?part=battery');
  const panel = page.locator('[data-part-panel]'), mast = page.locator('[data-configurator] input').first();
  await expect(panel).toBeInViewport({ ratio: 1 });
  await expect(mast).toBeHidden(); // so it neither shines through nor takes the focus behind the panel
  await page.getByRole('button', { name: 'Close the part' }).click();
  await expect(panel).toBeHidden();
  await expect(mast).toBeVisible();
});

test('the mast is a concept: it can be seen, not selected', async ({ page }) => {
  await open(page);
  const mast = configs.modules.find((m) => m.id === 'mast')!, card = page.getByRole('listitem').filter({ has: page.getByRole('heading', { name: mast.name }) });
  await expect(card).toContainText(mast.availability);
  await expect(card).toContainText(mast.reason);
  await expect(card.getByRole('switch')).toBeDisabled();
  await expect(page.getByRole('switch')).toHaveCount(1); // and it is the only module
  const name = (await card.getByText(mast.name).boundingBox())!;
  await page.mouse.click(name.x + 5, name.y + 5);
  await expect(page).toHaveURL(/\/robot\/$/);
  expect((await view(page, 'visibleParts')).length).toBe(solid('v0').length);
});

test('a link opens the configuration and the part; an unknown one shows the base robot and says so', async ({ page }) => {
  test.slow(); // five loads of the 3D view: 78 of the 90 seconds on a busy computer without a graphics card
  await open(page, '?config=v0&part=battery');
  expect(await view(page, 'selected')).toBe('battery');
  await expect(page.getByRole('region', { name: part('battery').name })).toBeVisible();
  // The last three are old links: these modules are gone
  for (const query of ['?config=v9', '?config=v0-deck', '?config=v0-cover&part=battery', '?config=v0-cover-deck&part=deck_plate']) {
    await open(page, query);
    await expect(page.locator('#config-notices'), query).toContainText('a configuration that does not exist');
    await expect(page).toHaveURL(query.includes('battery') ? /\?config=v0&part=battery$/ : /\?config=v0$/);
    expect((await view(page, 'visibleParts')).length).toBe(solid(configs.default).length);
  }
  await expect(page.locator('#config-notices')).toContainText('a part that does not exist');
});

test('dragging turns the robot and selects nothing', async ({ page }) => {
  await open(page);
  const from = (await pointOf(page, 'wheel_left'))!;
  await page.mouse.move(from.x, from.y);
  await page.mouse.down();
  await page.mouse.move(from.x + 40, from.y, { steps: 4 });
  await rest(page);
  await page.mouse.up();
  await still(page);
  expect(await view(page, 'selected')).toBeNull();
  expect((await pointOf(page, 'wheel_left'))!.x).not.toBeCloseTo(from.x, 0);
  // Beside the robot: lets go of a part
  await page.getByRole('button', { name: 'Corner' }).click();
  await clickPart(page, 'wheel_left');
  expect(await view(page, 'selected')).toBe('wheel_left');
  const box = (await page.locator('canvas').boundingBox())!;
  await page.mouse.click(box.x + 12, box.y + box.height * 0.6);
  expect(await view(page, 'selected')).toBeNull();
});

test('the wheel scrolls the page, and zooms only with Ctrl', async ({ page }) => {
  await open(page);
  const wheels = async () => { const [a, b] = [(await pointOf(page, 'wheel_left'))!, (await pointOf(page, 'lidar_head'))!]; return Math.hypot(a.x - b.x, a.y - b.y); };
  const before = await wheels(), box = (await page.locator('canvas').boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.keyboard.down('Control');
  await page.mouse.wheel(0, -100);
  await page.keyboard.up('Control');
  await expect.poll(wheels).toBeGreaterThan(before * 1.1);
  expect(await page.evaluate(() => scrollY)).toBe(0);
  await page.getByRole('button', { name: 'Zoom out' }).click();
  await page.getByRole('button', { name: 'Corner' }).click();
  await still(page);
  expect(Math.abs((await wheels()) - before)).toBeLessThan(1);
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.wheel(0, 300);
  await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(100);
});

test('the view works from the keyboard', async ({ page }) => {
  await open(page);
  const canvas = page.getByRole('application', { name: /3D model/ });
  await page.getByRole('navigation', { name: 'Robot' }).getByRole('link', { name: 'Drawings' }).focus(); // the last link before the view
  await page.keyboard.press('Tab');
  await expect(canvas.or(page.getByRole('button', { name: 'Zoom in' })).and(page.locator(':focus'))).toHaveCount(1);
  await canvas.focus();
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Tab');
  await expect(canvas).toBeFocused();
  expect(await canvas.evaluate((e) => getComputedStyle(e).outlineStyle)).toBe('solid');
  const before = (await pointOf(page, 'wheel_left'))!;
  await page.keyboard.press('ArrowRight');
  await still(page);
  expect(await pointOf(page, 'wheel_left')).not.toEqual(before);
  await page.keyboard.press('Home');
  await still(page);
  const again = (await pointOf(page, 'wheel_left'))!;
  expect(Math.hypot(again.x - before.x, again.y - before.y)).toBeLessThan(1);
  await clickPart(page, 'wheel_left');
  await page.keyboard.press('Escape');
  expect(await view(page, 'selected')).toBeNull();
  for (const name of ['Corner', 'Front', 'Side', 'Top', 'Dimensions', 'All parts', 'Drive']) {
    await page.getByRole('group').getByRole('button', { name, exact: true }).first().focus();
    await page.keyboard.press('Enter');
  }
  await expect(page.getByRole('button', { name: 'Drive' })).toHaveAttribute('aria-pressed', 'true');
});

test('the robot comes apart, and one system can stand alone', async ({ page }) => {
  await open(page);
  const slider = page.getByRole('slider', { name: 'Take apart' }), battery = (await pointOf(page, 'battery'))!, rail = (await pointOf(page, 'rail_bottom_left'))!;
  await slider.focus();
  await page.keyboard.press('End');
  await still(page);
  const apart = [(await pointOf(page, 'battery'))!, (await pointOf(page, 'rail_bottom_left'))!];
  expect(apart[1].y - apart[0].y - (rail.y - battery.y)).toBeGreaterThan(40); // the battery rises out of the frame
  await page.getByRole('button', { name: 'Drive', exact: true }).click();
  await still(page);
  expect((await view(page, 'visibleParts')).sort()).toEqual(solid('v0').filter((id) => part(id).system === 'drive').sort());
  await expect(page.locator('[data-says]')).toHaveText('Showing only Drive.');
  await page.getByRole('button', { name: 'Sensors', exact: true }).click();
  expect((await view(page, 'visibleParts')).sort()).toEqual(solid('v0').filter((id) => ['drive', 'sensors'].includes(part(id).system)).sort());
  await page.getByRole('button', { name: 'All parts' }).click();
  expect((await view(page, 'visibleParts')).length).toBe(solid('v0').length);
});

const dimensionGroups: [string, string[]][] = [['Overall', ['length', 'width', 'height', 'frame_top']], ['Wheels', ['wheel_diameter', 'track_width']], ['Sensor heights', ['lidar_height', 'camera_height']]];
test('the dimensions are those of robot.json and move with the robot', async ({ page }) => {
  await open(page);
  await page.getByRole('slider', { name: 'Take apart' }).fill('60');
  await page.getByRole('button', { name: 'Dimensions' }).click();
  await still(page);
  await expect(page.locator('[data-explode]')).toHaveValue('0');
  // One group at a time, so that the labels do not cover the robot
  for (const [group, ids] of dimensionGroups) {
    await page.getByRole('button', { name: group }).click();
    await still(page);
    expect(await page.locator('[data-dimension]:visible').evaluateAll((all) => all.map((e) => (e as HTMLElement).dataset.dimension))).toEqual(ids);
  }
  await page.getByRole('button', { name: 'Wheels' }).click();
  const wheel = page.locator('[data-dimension=wheel_diameter]');
  for (const d of robot.dimensions) await expect(page.locator(`[data-dimension=${d.id}]`)).toContainText(quantity(d));
  // The label of the wheel sits on the wheel, also after a turn
  for (const key of ['', 'ArrowLeft']) {
    if (key) await page.locator('canvas').press(key);
    await still(page);
    const label = (await wheel.boundingBox())!, at = (await pointOf(page, 'wheel_left'))!;
    expect(Math.max(label.x - at.x, at.x - label.x - label.width)).toBeLessThan(10); // it may stand aside, but it still reaches the wheel
    expect(Math.abs(label.y + label.height / 2 - at.y)).toBeLessThan(90);
  }
  await page.getByRole('button', { name: 'Dimensions' }).click();
  await still(page);
  await expect(wheel).toBeHidden();
});

for (const [width, height] of [[390, 844], [820, 1180], [960, 800], [1024, 768], [1100, 800], [1160, 800], [1280, 800], [1440, 900], [1920, 1080]]) {
  test(`at ${width} x ${height} the robot and its dimensions stay clear of the title, the buttons, the edge and each other`, async ({ page }, { project }) => {
    test.skip((width < 960) !== (project.name === 'phone'), 'a size for the other project');
    await page.setViewportSize({ width, height });
    await open(page);
    for (const [ruled, ids] of [['', []], ...dimensionGroups] as [string, string[]][]) {
      if (ruled === 'Overall') await page.getByRole('button', { name: 'Dimensions' }).click();
      if (ruled) await page.getByRole('button', { name: ruled }).click();
      // The smaller groups only from the first view: each picture takes long without a graphics card
      for (const look of ids.length === 2 ? ['Corner'] : ['Corner', 'Front', 'Side', 'Top']) {
        await page.getByRole('button', { name: look, exact: true }).click();
        await still(page);
        const found = await page.evaluate(() => {
          // The box of the title is wider than its letters, and the range around the letters is higher
          const ink = (e: HTMLElement) => {
            const text = document.createRange(), { left, right, top, bottom } = e.getBoundingClientRect();
            text.selectNodeContents(e);
            return e.matches('h1') ? { left, right: text.getBoundingClientRect().right, top, bottom } : { left, right, top, bottom };
          };
          const boxes = (selector: string) => [...document.querySelectorAll<HTMLElement>(selector)].filter((e) => e.offsetParent && e.style.opacity !== '0').map((e) => ({ what: e.textContent!.trim(), box: ink(e) }));
          const robot = { what: 'the robot', box: document.querySelector<HTMLElement & { robotView: { extent: DOMRect } }>('[data-explorer]')!.robotView.extent };
          const view = document.querySelector('[data-view]')!.getBoundingClientRect();
          const labels = boxes('[data-dimension]'), things = [robot, ...labels], around = boxes('[data-explorer] :is(h1, .badge > *, button, .explode)');
          const over = ({ left, right, top, bottom }: typeof robot.box, b: typeof robot.box) => left < b.right && right > b.left && top < b.bottom && bottom > b.top;
          // On a phone the buttons are below the view
          const controls = boxes('[data-controls] :is(button, .explode)').filter(({ box }) => box.right > view.right - 8 || box.left < view.left + 8).map(({ what }) => `${what} touches the edge`);
          return (innerWidth < 960 ? [] : controls).concat(labels.flatMap((label, i) => labels.slice(0, i).filter((other) => over(label.box, other.box)).map((other) => `${label.what} lies on ${other.what}`)), things.flatMap(({ what, box }) => [
            ...(box.left < view.left || box.right > view.right || box.top < view.top || box.bottom > view.bottom ? [`${what} leaves the view`] : []),
            ...around.filter((other) => over(box, other.box)).map((other) => `${what} is under ${other.what}`),
          ]));
        });
        const text = `${look} ${ruled}`;
        expect(found, text).toEqual([]);
        const labels = await page.locator('[data-dimension]').evaluateAll((all) => all.filter((e) => e.offsetParent && e.style.opacity === '1').length);
        expect(labels, text).toBe(ids.length);
      }
    }
  });
}

test('on a phone a list says what each dimension is and where it comes from', async ({ page }, { project }) => {
  await open(page);
  const list = page.locator('[data-legend]');
  await expect(list).toBeHidden();
  await page.getByRole('button', { name: 'Dimensions' }).click();
  if (project.name !== 'phone') {
    // With more room the labels in the picture say it themselves
    await expect(list).toBeHidden();
    await expect(page.locator('[data-dimension=height]')).toHaveText(/Overall height.*estimate/);
    return;
  }
  await expect(list).toContainText('No dimension is measured on a real robot yet.');
  for (const [group, ids] of dimensionGroups) {
    await page.getByRole('button', { name: group }).click();
    await expect(list.locator('dl div:visible')).toHaveCount(ids.length);
    for (const d of robot.dimensions.filter(({ id }) => ids.includes(id))) await expect(list.locator('dl div:visible', { hasText: d.label })).toContainText(`${quantity(d)} ${statusLabel(d.status)}`);
  }
});

test('it draws only when something changes, and not while it is out of sight', async ({ page }) => {
  await open(page);
  const idle = await view(page, 'frames');
  await page.waitForTimeout(600);
  expect(await view(page, 'frames')).toBe(idle);
  await page.locator('#next').scrollIntoViewIfNeeded();
  await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
  await page.waitForTimeout(200);
  const away = await view(page, 'frames');
  await page.evaluate(() => document.querySelector<HTMLElement>('details[data-part=battery] summary')!.click());
  await page.waitForTimeout(400);
  expect(await view(page, 'frames')).toBe(away);
  expect(await view(page, 'selected')).toBe('battery');
  await page.evaluate(() => scrollTo(0, 0));
  await expect.poll(() => view(page, 'frames')).toBeGreaterThan(away);
});

test('a phone can turn the robot and still scroll past it', async ({ page }, { project }) => {
  test.skip(project.name !== 'phone', 'needs touch');
  await open(page);
  const box = (await page.locator('canvas').boundingBox())!, middle = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  const session = await page.context().newCDPSession(page);
  const swipe = async (dx: number, dy: number) => {
    const at = (t: number) => [{ x: middle.x + dx * t, y: middle.y + dy * t }];
    await session.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(0) });
    for (let i = 1; i <= 8; i++) await session.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(i / 8) });
    await rest(page);
    await session.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  };
  const before = (await pointOf(page, 'lidar_head'))!;
  await swipe(60, 0);
  await still(page);
  expect(await page.evaluate(() => scrollY)).toBe(0);
  expect(Math.abs((await pointOf(page, 'lidar_head'))!.x - before.x)).toBeGreaterThan(10);
  // Two fingers that move apart bring the robot closer
  const spread = async () => { const [a, b] = [(await pointOf(page, 'lidar_head'))!, (await pointOf(page, 'battery'))!]; return Math.hypot(a.x - b.x, a.y - b.y); };
  const far = await spread(), fingers = (by: number) => [-1, 1].map((s, id) => ({ x: middle.x + s * by, y: middle.y, id }));
  await session.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: fingers(40) });
  for (const by of [45, 50, 55, 60]) await session.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: fingers(by) });
  await session.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await still(page);
  expect(await spread()).toBeGreaterThan(far * 1.3);
  await swipe(0, -200);
  await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(80);
  expect(await view(page, 'selected')).toBeNull();
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
});

test.describe('without JavaScript', () => {
  test.use({ javaScriptEnabled: false });
  test('the drawing, the modules, every part and the files are there', async ({ page }) => {
    await page.goto('');
    await expect(page.getByRole('img', { name: /Line drawing/ })).toBeVisible();
    await expect(page.locator('noscript p')).toBeVisible();
    await expect(page.locator('[data-controls]')).toBeHidden();
    await expect(page.getByRole('switch')).toHaveCount(0);
    await expect(page.locator('details[data-part]')).toHaveCount(parts.parts.length);
    const wheel = page.locator('details[data-part=wheel_left]');
    await wheel.locator('summary').click();
    await expect(wheel.getByRole('row', { name: 'Diameter' })).toBeVisible();
    await expect(wheel.getByRole('link', { name: 'STEP file' })).toBeVisible();
    for (const c of configs.configs) {
      const row = page.getByRole('row').filter({ has: page.getByRole('cell', { name: c.name, exact: true }) });
      await expect(row).toContainText(cost(c.cost, configs.currency));
      await expect(row.getByRole('link')).toHaveAttribute('href', `/robot/${c.files.step}`);
    }
  });
});

test('without WebGL the drawing stays, with a message, and the rest works', async ({ page }) => {
  await page.addInitScript(() => { HTMLCanvasElement.prototype.getContext = () => null; });
  await page.goto('');
  await expect(page.locator('[data-message]')).toContainText('cannot show the robot in 3D');
  const drawing = page.getByRole('img', { name: /Line drawing/ });
  await expect(drawing).toBeVisible();
  const [picture, message] = [(await drawing.boundingBox())!, (await page.locator('[data-message] > *').first().boundingBox())!];
  expect(message.y, 'the message is below the drawing').toBeGreaterThanOrEqual(picture.y + picture.height);
  await expect(page.getByText('Drag to turn it')).toBeHidden();
  await expect(page.locator('[data-total=price]')).toHaveText(price(config('v0').cost.eur, configs.currency));
  await openGroups(page);
  await page.locator('details[data-part=battery] summary').click();
  await expect(page.locator('details[data-part=battery]').getByRole('link', { name: 'STEP file' })).toBeVisible();
});

test('if the model does not load, or the graphics stop, the drawing is back and one can try again', async ({ page, faults }) => {
  await page.route('**/robot.glb', (route) => route.abort());
  await page.goto('');
  await expect(page.locator('[data-message]')).toContainText('could not be loaded', { timeout: 30_000 });
  faults.splice(0); // the browser reports the file that we kept from it
  await page.unroute('**/robot.glb');
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.locator('[data-explorer]')).toHaveAttribute('data-state', 'ready', { timeout: 30_000 });
  await expect(page.locator('[data-message]')).toBeEmpty();
  await page.locator('canvas').evaluate((c) => (c as HTMLCanvasElement).getContext('webgl2')!.getExtension('WEBGL_lose_context')!.loseContext());
  await expect(page.locator('[data-message]')).toContainText('has stopped');
  await expect(page.locator('canvas')).toHaveCount(0);
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.locator('[data-explorer]')).toHaveAttribute('data-state', 'ready', { timeout: 30_000 });
  expect((await view(page, 'visibleParts')).length).toBe(solid('v0').length);
});

test('the 3D code and the model stay within their budgets, and come after the page', async ({ page }, { project }) => {
  test.skip(project.name !== 'desktop', 'the files are the same');
  const loaded: { path: string; size: number }[] = [], dist = join(import.meta.dirname, '..', 'dist');
  page.on('requestfinished', (request) => {
    const path = new URL(request.url()).pathname.replace('/robot/', '');
    if (/\.(js|glb)$/.test(path)) loaded.push({ path, size: gzipSync(readFileSync(join(dist, path))).length });
  });
  await open(page);
  const sum = (end: string) => loaded.filter((f) => f.path.endsWith(end)).reduce((all, f) => all + f.size, 0);
  console.log(`gzip: all scripts of the page ${(sum('.js') / 1000).toFixed(1)} KB of 250, robot.glb ${(sum('.glb') / 1000).toFixed(1)} KB of 500`);
  expect(sum('.js')).toBeGreaterThan(50_000);
  expect(sum('.js')).toBeLessThanOrEqual(250_000);
  expect(sum('.glb')).toBeGreaterThan(0);
  expect(sum('.glb')).toBeLessThanOrEqual(500_000);
  expect(readFileSync(join(dist, 'index.html'), 'utf8')).not.toMatch(/robot-view\.[\w-]+\.js/);
});
