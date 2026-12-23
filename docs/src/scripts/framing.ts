// Where the camera stands so that the robot fills its frame on the page. Robot axes (x forward, y left, z up), millimetres and degrees.
// Nothing here touches the page or three.js, so the unit tests run in plain Node.

export type Point = readonly [number, number, number];

/** Unit vectors of a camera that looks at the robot: towards the camera, and the right and the up of the picture. */
export interface Basis {
  towards: Point;
  right: Point;
  up: Point;
}

const dot = (a: Point, b: Point) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

/** azimuth: from straight ahead towards the left of the robot. elevation: up from the ground. */
export function basis(azimuth: number, elevation: number): Basis {
  const a = (azimuth * Math.PI) / 180, e = (elevation * Math.PI) / 180;
  const [ca, sa, ce, se] = [Math.cos(a), Math.sin(a), Math.cos(e), Math.sin(e)];
  return { towards: [ce * ca, ce * sa, se], right: [-sa, ca, 0], up: [-se * ca, -se * sa, ce] };
}

/** Where the camera stands for every point to lie within `width` x `height` pixels, and no further away than that.
 *  `focal` is the distance in pixels from the eye to the picture. `x` and `y` are the middle of the points in the picture, in pixels right of and
 *  above `centre`: near things look larger, so it is not the middle of the robot. */
export function fit(points: Point[], centre: Point, { towards, right, up }: Basis, focal: number, width: number, height: number): { distance: number; x: number; y: number } {
  const seen = points.map((p): Point => {
    const from: Point = [p[0] - centre[0], p[1] - centre[1], p[2] - centre[2]];
    return [dot(from, right), dot(from, up), dot(from, towards)];
  });
  const nearest = Math.max(...seen.map((p) => p[2]));
  let distance = nearest + focal, x = 0, y = 0;
  // The size in the picture is close to 1 / distance, so each round leaves a small part of the error
  for (let round = 0; round < 6; round++) {
    const across = seen.map((p) => (focal * p[0]) / (distance - p[2])), upwards = seen.map((p) => (focal * p[1]) / (distance - p[2]));
    const [left, r, low, high] = [Math.min(...across), Math.max(...across), Math.min(...upwards), Math.max(...upwards)];
    [x, y] = [(left + r) / 2, (low + high) / 2];
    distance = nearest + (distance - nearest) * Math.max((r - left) / width, (high - low) / height);
  }
  return { distance, x, y };
}

/** The same direction as `goal`, as few degrees as possible from `now`: a view from the side never turns the long way round. */
export const nearestTurn = (now: number, goal: number): number => now + ((((goal - now) % 360) + 540) % 360) - 180;

/** Corners of a box around `centre`. */
export function corners([x, y, z]: Point, [l, w, h]: Point): Point[] {
  return [-0.5, 0.5].flatMap((i) => [-0.5, 0.5].flatMap((j) => [-0.5, 0.5].map((k): Point => [x + i * l, y + j * w, z + k * h])));
}
