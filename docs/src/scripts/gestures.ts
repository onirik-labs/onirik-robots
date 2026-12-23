// Mouse, touch, pen and keyboard on the 3D view. It says what a person means (turn, zoom, pick) and knows nothing about the robot.

export interface Handlers {
  /** Pixels that the surface of the robot should follow. */
  turn(dx: number, dy: number): void;
  pan(dx: number, dy: number): void;
  /** Around a point in the view, in pixels from its top left corner. */
  zoom(factor: number, x: number, y: number): void;
  pick(x: number, y: number): void;
  /** null: the pointer is not over the view, or is busy with something else. */
  hover(at: { x: number; y: number } | null): void;
  reset(): void;
  escape(): void;
}

const STILL = { mouse: 4, touch: 9 }; // pixels: a pointer that moved less has clicked
const THROW = 120; // ms: how long the robot keeps turning at the speed of the pointer when it is let go
const KEY_TURN = 40, KEY_ZOOM = 1.25; // pixels and factor for one key press

/** Returns a function that stops listening. */
export function listen(element: HTMLElement, handlers: Handlers): () => void {
  const stop = new AbortController();
  const down = new Map<number, { x: number; y: number }>();
  let moved = 0, start = { x: 0, y: 0 }, speed = { x: 0, y: 0, time: 0 };

  const on = <K extends keyof HTMLElementEventMap>(type: K, listener: (event: HTMLElementEventMap[K]) => void, options = {}) =>
    element.addEventListener(type, listener, { signal: stop.signal, ...options });
  const place = (event: MouseEvent) => {
    const box = element.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  };
  const spread = () => {
    const [a, b] = [...down.values()];
    return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, size: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)) };
  };

  // One finger sideways turns the robot; up and down stays with the browser, so a phone can still scroll past the view
  element.style.touchAction = 'pan-y';

  on('pointerdown', (event) => {
    if (event.pointerType === 'mouse' && event.button === 1) return;
    const at = place(event);
    if (!down.size) [moved, start, speed] = [0, at, { x: 0, y: 0, time: event.timeStamp }];
    else moved = Infinity; // a second finger is never a click
    down.set(event.pointerId, at);
    element.setPointerCapture(event.pointerId);
  });

  on('pointermove', (event) => {
    const at = place(event), last = down.get(event.pointerId);
    if (!last) {
      if (event.pointerType !== 'touch' && !down.size) handlers.hover(at);
      return;
    }
    if (down.size === 2) {
      const before = spread();
      down.set(event.pointerId, at);
      const after = spread();
      handlers.zoom(after.size / before.size, after.x, after.y);
      handlers.pan(after.x - before.x, after.y - before.y);
      return;
    }
    moved = Math.max(moved, Math.hypot(at.x - start.x, at.y - start.y));
    if (moved < STILL[event.pointerType === 'touch' ? 'touch' : 'mouse']) return;
    handlers.hover(null);
    element.dataset.dragging = '';
    down.set(event.pointerId, at);
    const [dx, dy] = [at.x - last.x, at.y - last.y], time = Math.max(1, event.timeStamp - speed.time);
    speed = { x: dx / time, y: dy / time, time: event.timeStamp };
    if (event.buttons & 2 || event.shiftKey) handlers.pan(dx, dy);
    else handlers.turn(dx, dy);
  });

  const up = (event: PointerEvent) => {
    if (!down.delete(event.pointerId)) return;
    delete element.dataset.dragging;
    if (event.type === 'pointercancel' || down.size) return;
    if (moved < STILL[event.pointerType === 'touch' ? 'touch' : 'mouse']) {
      if (event.button === 0) handlers.pick(start.x, start.y);
    } else if (Number.isFinite(moved) && event.timeStamp - speed.time < 60 && !event.shiftKey && event.button === 0) {
      handlers.turn(speed.x * THROW, speed.y * THROW);
    }
  };
  on('pointerup', up);
  on('pointercancel', up);
  on('pointerleave', () => handlers.hover(null));
  on('contextmenu', (event) => event.preventDefault()); // the right button moves the view

  // A plain wheel scrolls the page, as everywhere else. Ctrl and wheel zooms; a pinch on a trackpad arrives as the same event
  on('wheel', (event) => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    const { x, y } = place(event);
    handlers.zoom(Math.exp(-Math.max(-30, Math.min(30, event.deltaY)) * 0.01), x, y);
  }, { passive: false });

  on('keydown', (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const middle = () => [element.clientWidth / 2, element.clientHeight / 2] as const;
    const keys: Record<string, () => void> = {
      ArrowLeft: () => handlers.turn(-KEY_TURN, 0),
      ArrowRight: () => handlers.turn(KEY_TURN, 0),
      ArrowUp: () => handlers.turn(0, -KEY_TURN),
      ArrowDown: () => handlers.turn(0, KEY_TURN),
      '+': () => handlers.zoom(KEY_ZOOM, ...middle()),
      '=': () => handlers.zoom(KEY_ZOOM, ...middle()),
      '-': () => handlers.zoom(1 / KEY_ZOOM, ...middle()),
      Home: handlers.reset,
      Escape: handlers.escape,
    };
    if (!Object.hasOwn(keys, event.key)) return;
    event.preventDefault();
    keys[event.key]();
  });

  return () => stop.abort();
}
