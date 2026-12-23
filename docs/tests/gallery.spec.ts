import { expect, test } from '@playwright/test';

test('a tap on a photo opens the pictures of that step, and the arrows go through them', async ({ page }) => {
  await page.goto('start-here/motor-test/#step-0a');
  // The photos are not in git: a build without them (a fork, or CI without the key) has none to tap. What stops for a missing photo is `make site`
  test.skip((await page.locator('.photo').count()) === 0, 'this build has no photos: make photos, then make docs');
  const step = page.locator('.pictures').filter({ has: page.locator('.photo') }).filter({ visible: true }).first();
  const all = await step.locator('.frame, .photo').count();
  const before = await step.locator('.frame').count();
  await step.locator('.photo a').first().click();
  const gallery = page.getByRole('dialog', { name: 'Pictures of this step' });
  await expect(gallery).toBeVisible();
  await expect(gallery.locator('[data-count]')).toHaveText(`${before + 1} of ${all}`);
  await expect(gallery.locator('figure')).toHaveCount(all);
  if (before > 0) {
    await page.keyboard.press('ArrowLeft');
    await expect(gallery.locator('[data-count]')).toHaveText(`${before} of ${all}`);
    const colour = (root: typeof gallery) => root.locator('svg .wire').first().evaluate((e) => getComputedStyle(e).stroke);
    expect(await colour(gallery), 'a drawing keeps its colours').toBe(await colour(step));
    await gallery.getByRole('button', { name: 'Next picture' }).click();
    await expect(gallery.locator('[data-count]')).toHaveText(`${before + 1} of ${all}`);
  }
  if (process.env.SHOTS) { await page.waitForTimeout(800); await page.screenshot({ path: `${process.env.SHOTS}/gallery-${test.info().project.name}.png` }); }
  await page.keyboard.press('Escape');
  await expect(gallery).toBeHidden();
  await expect(page).toHaveURL(/motor-test\/(#.*)?$/);
});

test('a table step has no why and sources, the Markdown twin has them', async ({ page, request }) => {
  await page.goto('start-here/motor-test/');
  await expect(page.getByText('Why and sources')).toHaveCount(0);
  expect(await (await request.get('start-here/motor-test.md')).text()).toContain('Why and sources');
});
