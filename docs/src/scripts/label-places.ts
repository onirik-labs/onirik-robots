// Where the labels of the dimension lines go: each label is on its own line or right beside it, no label lies on another, and all of them stay in the frame.
// Nothing here touches the page or three.js, so the unit tests run in plain Node.

export interface Spot { x: number; y: number }
/** A line in the picture, with half the width and half the height of its label. */
export interface Labelled { ends: [Spot, Spot]; w: number; h: number }
export interface Frame { left: number; top: number; right: number; bottom: number }
/** A place for the middle of a label. `choice` names it, so that the label can keep it while the robot turns. */
export interface Place extends Spot { choice: string }

// The middle of the line first, then further along; on the line first, then beside it
const ALONG = [0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8, 0.1, 0.9, 0, 1];
const BESIDE = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1]];
const NEAR = 3; // pixels between a label and its line, if it stands beside it
const GAP = 3; // pixels between two labels
const TRIES = 200; // enough for nearly every view of the robot, and few enough for a smooth turn if there is no answer

/** Does the line from a to b cross a label with its middle at `at`? */
function crosses([a, b]: [Spot, Spot], at: Spot, w: number, h: number): boolean {
  let [from, to] = [0, 1];
  for (const [p, d, half] of [[a.x - at.x, b.x - a.x, w], [a.y - at.y, b.y - a.y, h]]) {
    if (Math.abs(d) < 1e-9) {
      if (Math.abs(p) >= half) return false;
      continue;
    }
    const [one, two] = [(-half - p) / d, (half - p) / d];
    [from, to] = [Math.max(from, Math.min(one, two)), Math.min(to, Math.max(one, two))];
  }
  return from < to;
}

/** A place for every label, or null for one that has no room from here: then another view shows it. `before` is the last answer, or empty. */
export function places(labels: Labelled[], frame: Frame, before: (Place | null)[] = []): (Place | null)[] {
  const options = labels.map(({ ends: [a, b], w, h }, i) => {
    const found: (Place & { cost: number })[] = [];
    for (const [along, t] of ALONG.entries()) for (const [beside, [dx, dy]] of BESIDE.entries()) {
      const on = { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t };
      // At the edge of the frame a label moves in, as long as it stays at its line
      const x = Math.max(frame.left + w, Math.min(frame.right - w, on.x + dx * (w + NEAR))), y = Math.max(frame.top + h, Math.min(frame.bottom - h, on.y + dy * (h + NEAR)));
      if (Math.abs(x - on.x) > w + NEAR + 1 || Math.abs(y - on.y) > h + NEAR + 1) continue;
      const choice = `${along} ${beside}`;
      // A label that crosses the line of another dimension can be taken for its label
      const others = labels.filter((other, j) => j !== i && crosses(other.ends, { x, y }, w, h)).length;
      found.push({ x, y, choice, cost: choice === before[i]?.choice ? -1 : others * 20 + along * 2 + beside });
    }
    return found.sort((one, two) => one.cost - two.cost);
  });
  const clear = (i: number, at: Spot, j: number, other: Spot) =>
    Math.abs(at.x - other.x) >= labels[i].w + labels[j].w + GAP || Math.abs(at.y - other.y) >= labels[i].h + labels[j].h + GAP;

  const now: (Place | null)[] = labels.map(() => null);
  let best = now, most = 0, tries = 0;
  /** Places the labels that are left, the one with the fewest places first. If one has none any more, the one before it moves on. */
  const search = (left: { i: number; free: Place[] }[], placed: number): boolean => {
    if (placed > most) [best, most] = [[...now], placed];
    if (!left.length) return true;
    const next = left.reduce((a, b) => (b.free.length < a.free.length ? b : a));
    for (const { x, y, choice } of next.free) {
      if (++tries > TRIES) return false;
      now[next.i] = { x, y, choice };
      const rest = left.filter((label) => label !== next).map(({ i, free }) => ({ i, free: free.filter((at) => clear(i, at, next.i, { x, y })) }));
      if (rest.every(({ free }) => free.length) && search(rest, placed + 1)) return true;
      now[next.i] = null;
    }
    return false;
  };
  search(options.map((free, i) => ({ i, free })).filter(({ free }) => free.length), 0);
  for (const [i, place] of best.entries()) best[i] = place ?? options[i].find((at) => best.every((other, j) => !other || clear(i, at, j, other))) ?? null;
  return best;
}
