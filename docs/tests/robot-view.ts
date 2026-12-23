// What the specs ask the 3D view of the robot page. It answers through `robotView` (src/scripts/explorer.ts).
import type { Page } from '@playwright/test';
import { expect } from './site.ts';

interface RobotView {
  visibleParts: string[];
  selected: string | null;
  moving: boolean;
  frames: number;
  extent: { left: number; top: number; right: number; bottom: number } | null;
  pointOf(part: string): { x: number; y: number } | null;
}
export type Explorer = HTMLElement & { robotView: RobotView };

export const view = <K extends keyof RobotView>(page: Page, key: K) => page.locator('[data-explorer]').evaluate((e, k) => (e as Explorer).robotView[k as 'frames'], key) as Promise<RobotView[K]>;
export const pointOf = (page: Page, id: string) => page.locator('[data-explorer]').evaluate((e, k) => (e as Explorer).robotView.pointOf(k), id);
/** Nothing moves any more. Wait for this, and not a number of seconds: without a graphics card the browser can hold back a frame for more than ten. */
export const still = (page: Page) => page.evaluate(async () => {
  const { robotView } = document.querySelector<Explorer>('[data-explorer]')!;
  // Look after the end of a frame: only there does the view learn that a panel has opened or closed, and it moves the robot in the next one
  do await new Promise((done) => requestAnimationFrame(() => setTimeout(done)));
  while (robotView.moving);
});

export async function open(page: Page, address = ''): Promise<void> {
  await page.goto(address);
  await expect(page.locator('[data-explorer]')).toHaveAttribute('data-state', 'ready', { timeout: 30_000 });
  await still(page);
}
export async function clickPart(page: Page, id: string): Promise<void> {
  await still(page); // after a button, the part is at its new place only when the view is drawn again
  const at = await pointOf(page, id);
  expect(at, `${id} is in sight`).not.toBeNull();
  await page.mouse.click(at!.x, at!.y);
  await still(page);
}
