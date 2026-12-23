// The plain text version of each tutorial: Markdown at a fixed address, and listed in llms.txt (docs/dev/TUTORIALS.md).
import { expect, test } from '@playwright/test';
import build from '../src/data/build-tutorial.json' with { type: 'json' };
import motor from '../src/data/motor-test.json' with { type: 'json' };
import wiring from '../src/data/wiring-tutorial.json' with { type: 'json' };

for (const [name, data] of [['build', build], ['motor-test', motor], ['wiring', wiring]] as const) test(`${name}: the whole tutorial and each step as Markdown`, async ({ request }) => {
  const whole = await request.get(`tutorials/${name}.md`);
  expect(whole.status()).toBe(200);
  expect(whole.headers()['content-type']).toContain('text/markdown');
  const text = await whole.text();
  expect(text).toContain('Never guess a polarity.');
  for (const step of data.steps) {
    expect(text).toContain(`## Step ${step.at}: ${step.title}`);
    expect(text).toContain(step.done);
    const one = await request.get(`tutorials/${name}-${step.at}.md`);
    expect(one.status(), step.at).toBe(200);
    expect(await one.text()).toContain(`## Step ${step.at}: ${step.title}`);
  }
});

test('what is not decided, the right and the wrong, and both ends of a cable are in the text', async ({ request }) => {
  expect(await (await request.get('tutorials/build-7.md')).text()).toContain('Not decided yet');
  const p1 = await (await request.get('tutorials/wiring-W4.md')).text();
  const p3 = await (await request.get('tutorials/wiring-W4b.md')).text();
  expect(await (await request.get('tutorials/wiring-4.md')).text()).toBe(p1); // the old file of a wiring step, from before W0 to W17 (2026-12-17) // each driver its own fuse after the + stud (owner, 2026-12-17)
  expect(p3).toContain('Never: DC+ without its fuse.');
  expect(p3).toContain('P3-left-1: from + stud');
  expect(p1).toContain('From 24 V power supply: +V.');
  expect(p1).toContain('P1-1: from 24 V supply, +V, any of screws 1 to 3 (ring)'); // each wire with both ends
  expect(await (await request.get('tutorials/wiring-W0.md')).text()).toContain('See Wiring notes: https://oniriklabs.ai/robot/reference/wiring-notes/'); // a detail that points to a page keeps its link
});

test('llms.txt lists the three tutorials', async ({ request }) => {
  const text = await (await request.get('llms.txt')).text();
  for (const name of ['build', 'motor-test', 'wiring']) expect(text).toContain(`https://oniriklabs.ai/robot/tutorials/${name}.md`);
});
