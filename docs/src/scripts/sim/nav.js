// nav-rs in the page: loads simulation/browser/onirik_nav.wasm (built from simulation/browser/navwasm) and wraps its C ABI.
// The module imports nothing; all data goes through its exported memory.

const STATUS = ['idle', 'driving', 'arrived', 'no path', 'map complete', 'blocked'];
// Why nav-rs refuses a goal: its PlanError codes, which nav_goal returns negated
const REFUSED = { 2: 'outside the map', 4: 'too near something there: click a little further from it', 5: 'no way there', 6: 'no room to turn there' };

export async function loadNav(url) {
  let instance;
  try {
    ({ instance } = await WebAssembly.instantiateStreaming(fetch(url), {}));
  } catch {
    // hosts that don't send application/wasm: compile from bytes instead
    const bytes = await (await fetch(url)).arrayBuffer();
    ({ instance } = await WebAssembly.instantiate(bytes, {}));
  }
  const ex = instance.exports;
  const f64 = (ptr, n) => new Float64Array(ex.memory.buffer, ptr, n);   // fresh view: memory may grow
  let grid = null;

  return {
    STATUS, REFUSED,
    /** Fresh, empty map; `start` is the axle pose [x, y, yaw]. */
    init(g, start, vMax, wMax) {
      grid = g;
      const r = ex.nav_init(g.ox, g.oy, g.res, g.w, g.h, start[0], start[1], start[2], vMax, wMax);
      if (r !== 0) throw new Error('nav-rs refused the map or limits');
    },
    /** One 2D scan (Float64Array of ranges, ccw from angleMin) taken at sensor pose [x, y, yaw]. */
    scan(ranges, pose, angleMin, angleStep, maxRange) {
      const p = ex.nav_scan_buffer(ranges.length);
      f64(p, ranges.length).set(ranges);
      return ex.nav_integrate(pose[0], pose[1], pose[2], angleMin, angleStep, maxRange);
    },
    /** Drive to pose `to`: 1 when a path was found, else minus the reason's code (REFUSED). */
    goal(from, to) { return ex.nav_goal(from[0], from[1], from[2], to[0], to[1], to[2]); },
    /** Explore: 1 when a frontier goal was set, 0 when none is left, -1 when some are left but none is reachable from here. */
    explore(from) { return ex.nav_explore(from[0], from[1], from[2]); },
    cancel() { ex.nav_cancel(); },
    /** One control tick at the axle pose; the twist to drive and what nav is doing. */
    tick(pose, dt) {
      const s = ex.nav_tick(pose[0], pose[1], pose[2], dt);
      const o = f64(ex.nav_out(), 8);
      return {
        status: STATUS[s] || 'error', v: o[0], w: o[1], verdict: o[2],
        goal: o[6] ? [o[3], o[4], o[5]] : null, exploring: o[7] === 1,
      };
    },
    /** The kept path as a Float64Array x0, y0, x1, y1, ... (a copy). */
    path() {
      const p = ex.nav_path();
      return f64(p, 2 * ex.nav_path_len()).slice();
    },
    /** The map's int8 log-odds, row by row from the origin (a view: read it before the next call). */
    map() { return new Int8Array(ex.memory.buffer, ex.nav_map(), grid.w * grid.h); },
  };
}
