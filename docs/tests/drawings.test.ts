// The sums behind the page with the drawings: what the window shows of a sheet, and what a card says about a part.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { card, cards, inSpanish, sheets } from '../src/scripts/drawing-data.ts';
import { keep, pan, reveal, scale, whole, zoom } from '../src/scripts/pan-zoom.ts';
import build from '../src/data/build.json' with { type: 'json' };

const sheet = { width: 210, height: 280 }, windows = [{ width: 756, height: 596 }, { width: 350, height: 540 }, { width: 350, height: 200 }];
const near = (a: number, b: number, text = '') => assert.ok(Math.abs(a - b) < 1e-9, `${text} ${a} is not ${b}`);

test('at first the whole sheet shows, in the middle of the window', () => {
  for (const window of windows) {
    const { x, y, width } = whole(sheet, window), height = (width * window.height) / window.width;
    near(x + width / 2, 105);
    near(y + height / 2, 140);
    assert.ok(width >= 210 - 1e-9 && height >= 280 - 1e-9);
    assert.ok(Math.abs(width - 210) < 1e-9 || Math.abs(height - 280) < 1e-9, 'and no larger than needed');
  }
});

test('a zoom keeps the spot under the pointer, and stops at the whole sheet and at twelve times', () => {
  for (const window of windows) {
    let view = zoom(whole(sheet, window), 4, window.width / 2, window.height / 2, sheet, window);
    near(scale(view, sheet, window), 4);
    const at = (v: typeof view, x: number, y: number) => [v.x + (x * v.width) / window.width, v.y + (y * v.width) / window.width];
    const before = at(view, 100, 60);
    view = zoom(view, 1.5, 100, 60, sheet, window);
    at(view, 100, 60).forEach((value, i) => near(value, before[i], 'the spot'));
    near(scale(zoom(view, 1000, 0, 0, sheet, window), sheet, window), 12);
    assert.deepEqual(zoom(view, 1e-3, 10, 10, sheet, window), whole(sheet, window));
  }
});

test('the sheet cannot leave the window', () => {
  for (const window of windows) {
    const view = zoom(whole(sheet, window), 5, window.width / 2, window.height / 2, sheet, window), height = (view.width * window.height) / window.width;
    const left = pan(view, 1e5, 1e5, sheet, window), right = pan(view, -1e5, -1e5, sheet, window);
    assert.deepEqual([left.x, left.y], [0, 0]);
    near(right.x + view.width, 210);
    near(right.y + height, 280);
    const back = pan(pan(view, 7, -9, sheet, window), -7, 9, sheet, window);
    near(back.x, view.x);
    near(back.y, view.y);
    assert.deepEqual(keep(view, sheet, window), view);
  }
});

test('a part that the keyboard reaches comes into the window, and the view stays where the part already shows', () => {
  const window = windows[0], view = pan(zoom(whole(sheet, window), 4, 0, 0, sheet, window), 1e5, 1e5, sheet, window), height = (view.width * window.height) / window.width;
  const box = { x: 150, y: 200, width: 20, height: 10 }, next = reveal(view, box, sheet, window);
  assert.ok(next.x <= 150 && next.x + next.width >= 170 && next.y <= 200 && next.y + height >= 210);
  assert.deepEqual(reveal(next, box, sheet, window), next);
});

test('every part on a sheet has a card, with a name in both languages', () => {
  for (const id of new Set(sheets.flatMap((s) => s.shows))) assert.ok(inSpanish(card(id).name), id);
  assert.ok(cards.length >= 43);
  assert.throws(() => inSpanish('no such text'), /es\.yaml/);
});

test('a card has the numbers of the data, with a decimal comma in Spanish', () => {
  const rail = card('rail_top_left'), row = build.cut_list.rows.find((r) => r.parts.includes('rail_top_left'))!;
  assert.deepEqual(rail.size, { en: `${row.length_mm} mm`, es: `${row.length_mm} mm` });
  assert.equal(rail.sheet, 'frame');
  assert.deepEqual(card('floor_plate').size, { en: '600 × 450 × 1 mm', es: '600 × 450 × 1 mm' });
  assert.deepEqual(card('wheel_clamp_right_upper').size, { en: '70 × 30 × 5 mm', es: '70 × 30 × 5 mm' });
  // The right bracket is the one on the sheet. The left one is its mirror image and gets the same sheet; bent, it has no DXF
  const left = card('wheel_bracket_left');
  assert.deepEqual([left.sheet, left.like, left.wait, left.files.map(([kind]) => kind)], ['wheel-bracket', ['wheel_bracket_right'], false, ['STEP']]);
  for (const { id, wait } of sheets) assert.equal(wait, false, id); // the wheels and casters are measured: no sheet waits
  assert.equal(card('lidar_head').sheet, null);
});
