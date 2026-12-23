// The window on a drawing: zoom, move, tap a part. It sets the viewBox of the SVG, so lines and letters stay sharp.
import { keep, pan, reveal, scale, type View, whole, zoom } from './pan-zoom.ts';

const STILL = { mouse: 4, touch: 10 }; // pixels: a pointer that moved less has tapped
export const DOUBLE = 350; // ms between the taps of a double tap
const FINGER = 14; // pixels around a tap where a part too small for a finger still counts
const SMALL = 28; // pixels
const KEY_STEP = 60, KEY_ZOOM = 1.5;

export interface Options {
  /** A tap: the part under it, or null beside every part. */
  pick(part: string | null): void;
  /** After every change: is it larger than the whole sheet? */
  zoomed(now: boolean): void;
}

export function drawingView(stage: HTMLElement, { pick, zoomed }: Options) {
  let svg: SVGSVGElement | null = null, sheet = { width: 1, height: 1 }, view: View | null = null, alone = false;
  const size = () => ({ width: stage.clientWidth || 1, height: stage.clientHeight || 1 });
  const now = () => view ?? whole(sheet, size());

  function draw(next: View | null): void {
    const window = size();
    // null is the whole sheet, also after the window changes
    view = next && scale(next, sheet, window) > 1.001 ? keep(next, sheet, window) : null;
    const { x, y, width } = now();
    svg?.setAttribute('viewBox', `${x} ${y} ${width} ${(width * window.height) / window.width}`);
    stage.toggleAttribute('data-zoomed', !!view);
    // While the whole sheet shows, a finger that moves up or down scrolls the page. Zoomed in or alone on the screen it moves the sheet
    stage.style.touchAction = view || alone ? 'none' : 'pan-y';
    zoomed(!!view);
  }
  const zoomAt = (factor: number, x = size().width / 2, y = size().height / 2) => draw(zoom(now(), factor, x, y, sheet, size()));

  const down = new Map<number, { x: number; y: number }>();
  let start = { x: 0, y: 0 }, moved = 0, tapped = { x: 0, y: 0, time: -DOUBLE };
  const place = (event: MouseEvent) => {
    const box = stage.getBoundingClientRect();
    return { x: event.clientX - box.left - stage.clientLeft, y: event.clientY - box.top - stage.clientTop };
  };
  const spread = () => {
    const [a, b] = [...down.values()];
    return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, size: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)) };
  };
  const limit = (event: PointerEvent) => STILL[event.pointerType === 'touch' ? 'touch' : 'mouse'];

  stage.addEventListener('pointerdown', (event) => {
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    const at = place(event);
    if (!down.size) [start, moved] = [at, 0];
    else moved = Infinity; // a second finger is never a tap
    down.set(event.pointerId, at);
    stage.setPointerCapture(event.pointerId);
  });
  stage.addEventListener('pointermove', (event) => {
    const last = down.get(event.pointerId), at = place(event);
    if (!last) return;
    if (down.size === 2) {
      const before = spread();
      down.set(event.pointerId, at);
      const after = spread();
      draw(pan(zoom(now(), after.size / before.size, before.x, before.y, sheet, size()), after.x - before.x, after.y - before.y, sheet, size()));
      return;
    }
    moved = Math.max(moved, Math.hypot(at.x - start.x, at.y - start.y));
    if (moved < limit(event)) return;
    down.set(event.pointerId, at);
    if (!view) return;
    stage.dataset.dragging = '';
    draw(pan(view, at.x - last.x, at.y - last.y, sheet, size()));
  });
  const up = (event: PointerEvent) => {
    if (!down.delete(event.pointerId)) return;
    delete stage.dataset.dragging;
    if (event.type === 'pointercancel' || down.size || moved >= limit(event)) return;
    const { x, y } = start, again = event.timeStamp - tapped.time < DOUBLE && Math.hypot(x - tapped.x, y - tapped.y) < 2 * STILL.touch;
    tapped = { x, y, time: again ? -DOUBLE : event.timeStamp };
    if (!again) pick(partAt(event.clientX, event.clientY, event.pointerType === 'touch'));
    else if (view) draw(null);
    else zoomAt(3, x, y);
  };
  stage.addEventListener('pointerup', up);
  stage.addEventListener('pointercancel', up);

  /** The smallest part at this point of the window, because a small one often lies on a large one. A finger also gets a small part that it just misses. */
  function partAt(x: number, y: number, finger: boolean): string | null {
    const shapes = [...stage.querySelectorAll<SVGGraphicsElement>('[data-part] > *')].map((shape) => ({ shape, box: shape.getBoundingClientRect() }));
    const beside = ({ box }: { box: DOMRect }) => Math.hypot(Math.max(box.left - x, 0, x - box.right), Math.max(box.top - y, 0, y - box.bottom));
    const hits = document.elementsFromPoint(x, y), area = ({ box }: { box: DOMRect }) => box.width * box.height;
    const on = shapes.filter(({ shape }) => hits.includes(shape)).sort((a, b) => area(a) - area(b));
    const near = shapes.filter((s) => finger && Math.min(s.box.width, s.box.height) < SMALL && beside(s) < FINGER).sort((a, b) => beside(a) - beside(b) || area(a) - area(b));
    const best = near[0] && (!on[0] || area(near[0]) < area(on[0])) ? near[0] : on[0];
    return best ? best.shape.closest<SVGGElement>('[data-part]')!.dataset.part! : null;
  }

  // A plain wheel scrolls the page. With ctrl it zooms; a pinch on a trackpad arrives as the same event. Alone on the screen there is no page to scroll
  stage.addEventListener('wheel', (event) => {
    if (!event.ctrlKey && !event.metaKey && !alone) return;
    event.preventDefault();
    const { x, y } = place(event);
    zoomAt(Math.exp(-Math.max(-60, Math.min(60, event.deltaY)) * (event.ctrlKey ? 0.01 : 0.004)), x, y);
  }, { passive: false });

  stage.addEventListener('keydown', (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const move = (dx: number, dy: number) => view && (() => draw(pan(view!, dx, dy, sheet, size()))); // the whole sheet has nowhere to go, so the page scrolls
    const keys: Record<string, (() => void) | null> = {
      '+': () => zoomAt(KEY_ZOOM), '=': () => zoomAt(KEY_ZOOM), '-': () => zoomAt(1 / KEY_ZOOM), 0: () => draw(null),
      ArrowLeft: move(KEY_STEP, 0), ArrowRight: move(-KEY_STEP, 0), ArrowUp: move(0, KEY_STEP), ArrowDown: move(0, -KEY_STEP),
    };
    const action = Object.hasOwn(keys, event.key) ? keys[event.key] : null;
    if (!action) return;
    event.preventDefault();
    action();
  });
  // Tab also reaches a part that is outside the window
  stage.addEventListener('focusin', (event) => {
    const part = (event.target as Element).closest<SVGGElement>('[data-part]');
    if (part && view && part.matches(':focus-visible')) draw(reveal(view, part.getBBox(), sheet, size()));
  });
  new ResizeObserver(() => draw(view)).observe(stage);

  return {
    /** Puts a sheet in the window. same: it is the same one in the other language, so it stays zoomed as it is. */
    show(next: SVGSVGElement, same: boolean): void {
      const { width, height } = next.viewBox.baseVal;
      [svg, sheet] = [next, { width, height }];
      stage.replaceChildren(next);
      draw(same ? view : null);
    },
    fit: () => draw(null),
    zoom: (factor: number) => zoomAt(factor),
    /** Alone on the screen: every finger and wheel is for the sheet. */
    setAlone(on: boolean): void {
      alone = on;
      draw(null);
    },
  };
}
