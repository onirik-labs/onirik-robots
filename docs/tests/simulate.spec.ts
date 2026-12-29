// The browser simulation: it starts in the page's own policy, the robot drives from the keyboard, and only its two pages have the wider policy.
import type { Page } from '@playwright/test';
import { expect, test } from './site.ts';

const ready = (page: Page) => expect(page.locator('.sim')).toHaveAttribute('data-ready', 'true', { timeout: 60_000 });

const sim = 'simulate/';

for (const path of [sim, 'start-here/try-in-browser/']) {
  test(`/robot/${path} runs the simulation, and only there may a script be made from a string`, async ({ page, request }) => {
    const response = await page.goto(path);
    expect(response!.headers()['content-security-policy']).toContain("'unsafe-eval'");
    await ready(page);
    await expect(page.locator('[data-sim="loading"]')).toBeHidden();
    await expect(page.locator('[data-sim="s-nav"]')).toHaveText(/idle|exploring|driving/);
    const strict = await request.get('reference/specs/');
    expect(strict.headers()['content-security-policy']).not.toContain("'unsafe-eval'");
  });
}

test('the robot drives forward while W is held, and stays put on its own', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'a keyboard');
  await page.goto(`${sim}?debug`);
  await ready(page);
  const x = () => page.evaluate(() => (window as unknown as { __sim: { data: { qpos: Float64Array } } }).__sim.data.qpos[0]);
  const x0 = await x();
  await page.waitForTimeout(1000);
  expect(Math.abs((await x()) - x0)).toBeLessThan(0.005);
  await page.locator('.sim').focus();
  await page.keyboard.down('KeyW');
  await expect.poll(async () => (await x()) - x0, { timeout: 30_000 }).toBeGreaterThan(0.05);
  await page.keyboard.up('KeyW');
});

test('Explore sets off, and the map grows', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'once is enough');
  test.setTimeout(180_000);
  type Sim = { __sim: { data: { qpos: Float64Array }; nav: { map(): Int8Array } } };
  await page.goto(`${sim}?debug`);
  await ready(page);
  const state = () => page.evaluate(() => {
    const { data, nav } = (window as unknown as Sim).__sim;
    return { x: data.qpos[0], y: data.qpos[1], seen: nav.map().reduce((n, c) => n + Number(c !== -128), 0) };
  });
  await expect.poll(async () => (await state()).seen).toBeGreaterThan(0); // the first scan is in
  const from = await state();
  await page.getByRole('button', { name: 'Explore' }).click();
  await expect(page.locator('[data-sim="s-nav"]')).toHaveText('exploring');
  // 0.1 m: without a graphics card the simulation runs much slower than real time, and the robot may turn first
  await expect.poll(async () => { const now = await state(); return Math.hypot(now.x - from.x, now.y - from.y); }, { timeout: 120_000 }).toBeGreaterThan(0.1);
  await expect.poll(async () => (await state()).seen).toBeGreaterThan(from.seen);
});

test('in the warehouse the view stays out of the walls and racks, and may look down from above them', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'once is enough');
  type Sim = { __sim: { look(from: number[], at: number[]): void; camAt(): number[] } };
  await page.goto(`${sim}?debug`);
  await ready(page);
  const from = async (eye: number[], at: number[]) => {
    await page.evaluate(([e, a]) => (window as unknown as Sim).__sim.look(e, a), [eye, at]);
    await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
    return page.evaluate(() => (window as unknown as Sim).__sim.camAt());
  };
  expect((await from([-8.5, -1.3, 1.25], [-5.6, 0, 0.3]))[0]).toBeGreaterThan(-7); // from behind the west wall
  expect((await from([4, -2.2, 1.25], [4, 0.5, 0.3]))[1]).toBeGreaterThan(-1.5); // from inside a rack
  expect((await from([4, -3, 9], [4, 0, 0.3]))[2]).toBeCloseTo(9, 1); // from above the racks: left where it is
});

test('a phone gets a joystick to drive with, and its controls are below the picture', async ({ page }, info) => {
  test.skip(info.project.name !== 'phone', 'a touch screen');
  await page.goto(sim);
  await expect(page.locator('.sim .stick')).toBeVisible();
  // the controls stand below the picture, not on it
  const box = async (part: string) => (await page.locator(`.sim ${part}`).boundingBox())!;
  const [picture, controls] = [await box('.scene'), await box('.info')];
  expect(controls.y).toBeGreaterThanOrEqual(picture.y + picture.height - 1);
  // and the button that starts it is on the first screen
  await expect(page.getByRole('button', { name: 'Explore' })).toBeInViewport({ ratio: 1 });
});

test('the joystick drives while a finger is on it, and whatever ends the touch lets go', async ({ page }, info) => {
  test.skip(info.project.name !== 'phone', 'a touch screen');
  test.setTimeout(300_000);
  type Sim = { __sim: { data: { qpos: Float64Array; ctrl: Float64Array }; hand: { id: number | null; x: number; y: number } } };
  await page.goto(`${sim}?debug`);
  await ready(page);
  const cdp = await page.context().newCDPSession(page), box = (await page.locator('.sim .stick').boundingBox())!;
  const middle = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  const touch = (type: 'touchStart' | 'touchMove' | 'touchEnd' | 'touchCancel', ...touchPoints: { x: number; y: number; id: number }[]) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints });
  const hand = () => page.evaluate(() => ({ ...(window as unknown as Sim).__sim.hand }));
  const wheels = () => page.evaluate(() => Math.max(...[...(window as unknown as Sim).__sim.data.ctrl].map(Math.abs)));
  const x = () => page.evaluate(() => (window as unknown as Sim).__sim.data.qpos[0]);
  // The wheels stop over 7 frames, and without a graphics card one frame may take several seconds
  const stopped = () => expect.poll(wheels, { timeout: 120_000 }).toBeLessThan(0.01);
  const free = { id: null, x: 0, y: 0 }, up = { x: middle.x, y: middle.y - 200, id: 1 }; // far outside the joystick: it still holds
  const press = async () => { await touch('touchStart', { ...middle, id: 1 }); await touch('touchMove', up); await expect.poll(async () => (await hand()).y).toBe(1); };

  await page.evaluate(() => { for (const name of ['touchstart', 'touchend']) addEventListener(name, (e) => { (window as unknown as { fingers: number }).fingers = (e as TouchEvent).touches.length; }, true); });
  const x0 = await x(), scroll = await page.evaluate(() => scrollY);
  await press();
  await expect.poll(async () => (await x()) - x0).toBeGreaterThan(0.1);
  expect((await hand()).x).toBe(0);
  expect(await page.evaluate(() => scrollY)).toBe(scroll); // the page stays where it is
  // a second finger elsewhere comes and goes: the first one still drives
  const other = { x: middle.x + 180, y: box.y - 100, id: 2 };
  await touch('touchStart', up, other);
  expect(await page.evaluate(() => (window as unknown as { fingers: number }).fingers)).toBe(2);
  await touch('touchEnd', other); // with a list, only that finger leaves
  await expect.poll(() => page.evaluate(() => (window as unknown as { fingers: number }).fingers)).toBe(1);
  expect((await hand()).y).toBe(1);
  await touch('touchEnd');
  expect(await hand()).toEqual(free);
  await stopped();

  await press();
  await touch('touchCancel'); // the system takes the touch: a call, a gesture of the phone
  expect(await hand()).toEqual(free);
  for (const name of ['blur', 'pagehide']) {
    await press();
    await page.evaluate((event) => window.dispatchEvent(new Event(event)), name);
    expect(await hand(), name).toEqual(free);
    await touch('touchEnd');
  }
  await stopped();
});

test('on a phone a swipe up or down on the view scrolls the page, and the buttons are large enough for a finger', async ({ page }, info) => {
  test.skip(info.project.name !== 'phone', 'a touch screen');
  await page.goto(sim);
  await ready(page);
  // OrbitControls sets "none", which keeps the visitor on the view: it is most of a phone's screen
  expect(await page.locator('.sim .view canvas').evaluate((canvas) => (canvas as HTMLElement).style.touchAction)).toBe('pan-y');
  for (const name of ['explore', 'stop', 'view-toggle', 'reset']) {
    expect((await page.locator(`[data-sim="${name}"]`).boundingBox())!.height, name).toBeGreaterThanOrEqual(40);
  }
});

test('Space presses the button that has the focus, and a scene that is not in the list opens the warehouse', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'a keyboard');
  await page.goto(`${sim}?scene=constructor`); // a name that every object answers to
  await ready(page);
  await expect(page.locator('[data-scene-pick="warehouse"]')).toHaveAttribute('aria-current', 'true');
  const camera = page.locator('[data-sim="view-toggle"]');
  await camera.focus();
  await page.keyboard.press('Space');
  await expect(camera).toHaveAttribute('aria-pressed', 'true');
});

test('the scanned office draws its scan with colour by direction, and the view stays over open floor', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'once is enough');
  type Sim = { splat?: { packedSplats: { numSplats: number; getNumSh(): number } }; look(from: number[], at: number[]): void; camAt(): number[] };
  await page.goto(`${sim}?scene=office&debug`);
  await ready(page);
  const scan = await page.evaluate(() => {
    const p = (window as unknown as { __sim: Sim }).__sim.splat?.packedSplats;
    return p ? { n: p.numSplats, sh: p.getNumSh() } : null;
  });
  test.skip(!scan, 'no scan in this build: make sim-assets');
  expect(scan!.n).toBeGreaterThan(500_000);
  expect(scan!.sh).toBe(3);
  // the wheel comes nearer here as in the warehouse: the frame after it must not put the camera back where it was
  const before = await page.evaluate(() => (window as unknown as { __sim: Sim }).__sim.camAt());
  const view = (await page.locator('.sim .view canvas').boundingBox())!;
  await page.mouse.move(view.x + view.width * 0.65, view.y + view.height * 0.5);
  for (let i = 0; i < 4; i++) await page.mouse.wheel(0, -120);
  await expect.poll(async () => {
    const now = await page.evaluate(() => (window as unknown as { __sim: Sim }).__sim.camAt());
    return Math.hypot(now[0] - before[0], now[1] - before[1], now[2] - before[2]);
  }).toBeGreaterThan(0.2);
  // from outside the room, behind its wall at y = -2.7: pulled in over the floor, between the wall and what it looks at
  await page.evaluate(() => (window as unknown as { __sim: Sim }).__sim.look([3.2, -3.4, 1.25], [3.755, 1.141, 0.3]));
  await expect.poll(() => page.evaluate(() => (window as unknown as { __sim: Sim }).__sim.camAt()[1])).toBeGreaterThan(-2.2);
  // and from the pulled-in place the wheel comes nearer at once: it starts from what the visitor sees, not from behind the wall
  const pulled = await page.evaluate(() => (window as unknown as { __sim: Sim }).__sim.camAt());
  for (let i = 0; i < 4; i++) await page.mouse.wheel(0, -120);
  await expect.poll(() => page.evaluate(() => (window as unknown as { __sim: Sim }).__sim.camAt()[1])).toBeGreaterThan(pulled[1] + 0.2);
});
