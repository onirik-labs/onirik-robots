// What the specs share. The `test` of every one: it also fails when a page logs an error, breaks its Content-Security-Policy or asks another host for something.
import { expect, type Locator, type Page, test as base } from '@playwright/test';

export { expect };
export const test = base.extend<{ faults: string[] }>({
  /** What went wrong so far. A test that expects a fault removes it: faults.splice(0). */
  faults: [async ({ page, baseURL }, use) => {
    const faults: string[] = [];
    page.on('console', (message) => { if (message.type() === 'error') faults.push(`console: ${message.text()} (${message.location().url})`); });
    page.on('pageerror', (error) => faults.push(`script: ${error.message}`));
    page.on('request', (request) => {
      const { protocol, origin } = new URL(request.url());
      if (protocol !== 'data:' && protocol !== 'blob:' && origin !== new URL(baseURL!).origin) faults.push(`external request: ${request.url()}`);
    });
    await page.exposeFunction('reportViolation', (text: string) => void faults.push(`policy: ${text}`));
    await page.addInitScript(() => document.addEventListener('securitypolicyviolation', (e) => {
      (window as unknown as { reportViolation(text: string): void }).reportViolation(`${e.violatedDirective} blocked ${e.blockedURI} ${e.sourceFile ?? ''}`);
    }));
    await use(faults);
    expect(faults).toEqual([]);
  }, { auto: true }],
});

/** Opens the groups of the parts list: on a phone they start closed. */
export const openGroups = (page: Page) => page.locator('details[data-group]').evaluateAll((groups) => { for (const group of groups as HTMLDetailsElement[]) group.open = true; });

/** Words on drawings that lie on each other or cross the border: one line for each fault. */
export const crowded = (drawings: Locator) => drawings.evaluateAll((all) => all.flatMap((figure) => {
  const svg = figure.querySelector('svg')!, { width, height } = svg.viewBox.baseVal;
  const words = [...svg.querySelectorAll('text')].map((text) => {
    const box = text.getBBox(), turn = text.getAttribute('transform')?.match(/rotate\(-90 ([\d.]+) ([\d.]+)\)/);
    // The height of a box has room for letters such as g, so take the middle of it
    const flat = { x: box.x, y: box.y + box.height * 0.25, w: box.width, h: box.height * 0.5 };
    if (!turn) return { text: text.textContent, ...flat };
    const [cx, cy] = [Number(turn[1]), Number(turn[2])];
    return { text: text.textContent, x: cx + flat.y - cy, y: cy - (flat.x + flat.w - cx), w: flat.h, h: flat.w };
  });
  const out = words.filter((a) => a.x < 6 || a.y < 6 || a.x + a.w > width - 6 || a.y + a.h > height - 6).map((a) => `${figure.id}: ${a.text} is outside`);
  const on = words.flatMap((a, i) => words.slice(i + 1).filter((b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h).map((b) => `${figure.id}: ${a.text} is on ${b.text}`));
  return [...out, ...on];
}));
