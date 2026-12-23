// The parts of the 3D view that are only sums: where the camera stands, where the dimension lines go, and what a configuration adds up to.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { dimensionLines } from '../src/scripts/dimension-lines.ts';
import { Eased } from '../src/scripts/eased.ts';
import { basis, corners, fit, nearestTurn, type Point } from '../src/scripts/framing.ts';
import { places, type Labelled } from '../src/scripts/label-places.ts';
import { totals } from '../src/scripts/totals.ts';
import robot from '../src/data/robot.json' with { type: 'json' };

const near = (a: number, b: number, by: number, text?: string) => assert.ok(Math.abs(a - b) <= by, `${text ?? ''} ${a} is not ${b}`);

test('the robot fills its frame from every side, and stays in it', () => {
  const box = corners([40, 0, 250], [680, 580, 510]), centre: Point = [40, 0, 250], focal = 1800;
  for (const azimuth of [0, 38, 90, 200]) for (const elevation of [3, 24, 89.9]) for (const [width, height] of [[900, 600], [330, 420]]) {
    const b = basis(azimuth, elevation), { distance, x, y } = fit(box, centre, b, focal, width, height);
    const along = (p: Point, axis: Point) => p.reduce((sum, value, i) => sum + (value - centre[i]) * axis[i], 0);
    const seen = box.map((p) => [b.right, b.up].map((axis, i) => (focal * along(p, axis)) / (distance - along(p, b.towards)) - [x, y][i]));
    const [wide, high] = [0, 1].map((i) => Math.max(...seen.map((p) => Math.abs(p[i]))));
    near(Math.max(wide / (width / 2), high / (height / 2)), 1, 0.01, `${azimuth} ${elevation} ${width}:`);
  }
});

test('a turn takes the short way', () => {
  assert.equal(nearestTurn(38, 0), 0);
  assert.equal(nearestTurn(350, 0), 360);
  assert.equal(nearestTurn(-200, 180), -180);
});

test('a number glides to its goal and stops there', () => {
  const number = new Eased(0);
  number.goal = 1;
  let steps = 1;
  while (number.step(1 / 60)) steps++;
  assert.equal(number.value, 1);
  assert.ok(steps > 10 && steps < 90, `${steps} steps`);
  assert.equal(number.step(1 / 60), false);
});

test('a dimension line stands beside the robot and keeps its length', () => {
  const box: [Point, Point] = [[-300, -290, 0], [380, 290, 510]];
  const [length, height, middle] = dimensionLines([
    { id: 'length', from_mm: [-300, -290, 0], to_mm: [380, -290, 0] },
    { id: 'height', from_mm: [-300, 290, 0], to_mm: [-300, 290, 510] },
    { id: 'middle', from_mm: [150, -264, 85], to_mm: [150, 264, 85] },
  ], box);
  assert.deepEqual(length.ends, [[-300, -350, 0], [380, -350, 0]]);
  assert.ok(height.ends.every(([x, y]) => x < -300 && y > 290));
  near(height.ends[1][2] - height.ends[0][2], 510, 1e-9);
  assert.deepEqual(middle.ends, [[150, -264, 85], [150, 264, 85]]);
  for (const line of [length, height, middle]) assert.equal(line.segments.length % 2, 0);
});

test('every dimension has its label, at its own line and clear of the others', () => {
  const box: [Point, Point] = [[-300, -292, 0], [382, 292, 512]], centre: Point = [41, 0, 256];
  const lines = dimensionLines(robot.dimensions as unknown as Parameters<typeof dimensionLines>[0], box), points = [...corners(centre, [682, 584, 512]), ...lines.flatMap((l) => l.segments)];
  // The space for the robot in four windows, with the labels in one line, in two lines, and with the numbers only
  const windows = [
    { width: 680, height: 588, view: 780, size: (chars: number) => [chars * 7.2 + 20, 25] },
    { width: 588, height: 352, view: 680, size: (chars: number) => [chars * 4.5 + 20, 42] },
    { width: 518, height: 320, view: 648, size: (chars: number) => [chars * 4.5 + 20, 42] },
    { width: 334, height: 370, view: 456, size: () => [76, 25] },
  ];
  for (const { width, height, view, size } of windows) {
    const frame = { left: 0, top: 0, right: width, bottom: height + 12 }, focal = view / 2 / Math.tan((12 * Math.PI) / 180);
    let before: ReturnType<typeof places> = [];
    for (const elevation of [3, 6, 24, 50, 89.9]) for (let azimuth = 0; azimuth < 360; azimuth += 10) {
      const b = basis(azimuth, elevation), { distance, x, y } = fit(points, centre, b, focal, width, height);
      const seen = (p: Point) => {
        const [right, up, towards] = [b.right, b.up, b.towards].map((axis) => axis.reduce((sum, value, i) => sum + value * (p[i] - centre[i]), 0)), by = focal / (distance - towards);
        return { x: width / 2 + right * by - x, y: height / 2 - (up * by - y) };
      };
      const labels = lines.map((line, i): Labelled => {
        const { label, value, unit, status } = robot.dimensions[i], [w, h] = size(`${label} ${value} ${unit} ${status}`.length);
        return { ends: [seen(line.ends[0]), seen(line.ends[1])], w: w / 2, h: h / 2 };
      });
      const standard = [[0, 6], [90, 6], [180, 89.9]].some(([a, e]) => a === azimuth && e === elevation);
      const found = places(labels, frame, standard ? [] : before), text = `${width} wide, from ${azimuth} and ${elevation}`;
      if (standard) assert.ok(found.every(Boolean), `${text}: a label is missing`);
      assert.ok(found.filter(Boolean).length >= labels.length - 1, `${text}: more than one label is missing`);
      for (const [i, at] of found.entries()) {
        if (!at) continue;
        const { w, h, ends: [p, q] } = labels[i];
        assert.ok(at.x - w >= -1 && at.x + w <= width + 1 && at.y - h >= -1 && at.y + h <= frame.bottom + 1, `${text}: ${robot.dimensions[i].id} leaves the frame`);
        const along = Array.from({ length: 101 }, (_, t) => ({ x: p.x + ((q.x - p.x) * t) / 100, y: p.y + ((q.y - p.y) * t) / 100 }));
        assert.ok(along.some((on) => Math.abs(on.x - at.x) <= w + 8 && Math.abs(on.y - at.y) <= h + 8), `${text}: ${robot.dimensions[i].id} is away from its line`);
        for (const [j, other] of found.slice(0, i).entries()) {
          if (other) assert.ok(Math.abs(at.x - other.x) >= w + labels[j].w || Math.abs(at.y - other.y) >= h + labels[j].h, `${text}: ${robot.dimensions[i].id} lies on ${robot.dimensions[j].id}`);
        }
      }
      before = found;
    }
  }
});

test('a label keeps its place on the line while the robot turns', () => {
  const frame = { left: 0, top: 0, right: 400, bottom: 300 }, line = (dx: number): Labelled => ({ ends: [{ x: 60 + dx, y: 150 }, { x: 340 + dx, y: 150 }], w: 40, h: 12 });
  const [first] = places([line(0)], frame), other: Labelled = { ends: [{ x: 205, y: 60 }, { x: 205, y: 240 }], w: 40, h: 12 };
  assert.equal(first!.choice, places([line(0)], frame, [first])[0]!.choice);
  // A line that comes across would send a new label somewhere else, and not this one
  assert.notEqual(places([line(5), other], frame)[0]!.choice, first!.choice);
  assert.equal(places([line(5), other], frame, [first, null])[0]!.choice, first!.choice);
});

test('totals are written like everywhere else', () => {
  const config = { mass_kg: 34.488, cost: { eur: 1235 }, dimensions_mm: { length: 681.3, width: 584, height: 511.5 } };
  assert.deepEqual(totals(config, 'EUR'), { mass: '34.5 kg', price: '1,235 EUR', size: '681.3 × 584 × 511.5 mm' });
});
