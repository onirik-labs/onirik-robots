// The scan that the browser simulation gives nav-rs (scripts/sim/nav.js)
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { rangesFrom } from '../src/scripts/sim/nav.js';

const N = 720, STEP = (2 * Math.PI) / N;
/** Where a range of the scan lies in the world. */
const point = (r: Float64Array, b: number, [x, y, yaw]: number[]) => {
  const a = yaw - Math.PI + (b + 0.5) * STEP;
  return [x + r[b] * Math.cos(a), y + r[b] * Math.sin(a)];
};

test('a wall stays one line while the robot turns and drives', () => {
  // the robot turns 0.14 rad and drives 6 cm during the scan; each ray meets the wall x = 3 from where the lidar was then
  const hits: number[] = [];
  for (let k = 0; k < N; k++) {
    const t = k / N, x = 0.06 * t, yaw = 0.14 * t, a = yaw - Math.PI + k * STEP;
    if (Math.cos(a) > 0.4) hits.push(3, (3 - x) * Math.tan(a));
  }
  const pose = [0.06, 0, 0.14];
  const r = rangesFrom(hits, [], pose, N, 8);
  const seen = [...r.keys()].filter((b) => Number.isFinite(r[b]));
  assert.ok(seen.length > 200);
  for (const b of seen) assert.ok(Math.abs(point(r, b, pose)[0] - 3) < 0.05, `bin ${b}`);
});

test('the nearest hit counts, a far one is nothing in range, and a gap is no reading', () => {
  const r = rangesFrom([2, 0, 1, 0, 0, 9], [-8, 0.01, 8, 0], [0, 0, 0], N, 8);
  assert.equal(r[N / 2], 1); // ahead: the hit at 1 m, not the one at 2 m, nor the ray that met nothing
  assert.equal(r[(3 * N) / 4], Infinity); // to the left: 9 m is past the range
  assert.equal(r[N - 1], Infinity); // behind: a ray that met nothing
  assert.ok(Number.isNaN(r[N / 4])); // to the right: no ray
});
