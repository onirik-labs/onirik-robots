// Connects the markup of RobotExplorer.astro and the parts list of the robot page to the 3D view. The chosen part and configuration live in `store`;
// how the robot is shown (taken apart, one system, dimensions) lives here. three.js starts to load with the page; the view is made when it comes on the screen.
import parts from '../data/parts.json';
import robot from '../data/robot.json';
import { langQuery } from './carry.ts';
import { configById, format } from './config-state.ts';
import { count } from './format.ts';
import { at } from './paths.ts';
import { store } from './site.ts';
import type { Look, View } from './robot-view.ts';

const root = document.querySelector<HTMLElement>('[data-explorer]')!;
const find = <E extends HTMLElement = HTMLElement>(selector: string) => root.querySelector<E>(selector)!;
const all = <E extends HTMLElement = HTMLElement>(selector: string) => [...root.querySelectorAll<E>(selector)];
const controls = find<HTMLFieldSetElement>('[data-controls]'), slider = find<HTMLInputElement>('[data-explode]'), rulers = find('[data-dimensions]');
const which = all('[data-dimension-group]'), dimensionsOf = (group: string) => robot.dimensions.filter((d) => find(`[data-dimension=${d.id}]`).dataset.of === group);
const panel = find('[data-part-panel]'), chips = all('[data-system]'), items = [...document.querySelectorAll<HTMLDetailsElement>('details[data-part]')];
const groups = new Set(items.map((item) => item.closest('section')!));
if (matchMedia('(max-width: 40rem)').matches) for (const group of groups) group.querySelector<HTMLDetailsElement>('[data-group]')!.open = false;
const partById = new Map(parts.parts.map((p) => [p.id, p]));
const systemName = (id: string) => robot.systems.find((s) => s.id === id)!.name;

let view: View | null = null;
// Asked for at once, so that it is there when the view comes on the screen. A failure shows only then, as a view that could not load
const load = () => { const module = import('./robot-view.ts'); module.catch(() => {}); return module; };
let loading = load();
const shown = { systems: [] as string[], explode: 0, dimensions: false, group: which[0].dataset.dimensionGroup! };

const say = (text: string) => { find('[data-says]').textContent = text; };

function refresh(): void {
  const { config, part } = store.get(), here = configById(store.catalog, config).parts;
  view?.show({ ...shown, parts: here, selected: part, dimensions: shown.dimensions ? dimensionsOf(shown.group).map((d) => d.id) : [] });
  slider.value = String(Math.round(shown.explode * 100));
  slider.setAttribute('aria-valuetext', shown.explode ? `${slider.value} percent apart` : 'Together');
  rulers.setAttribute('aria-pressed', String(shown.dimensions));
  find('[data-legend]').hidden = !shown.dimensions;
  // The groups take the place of the slider: the dimensions are those of the robot in one piece
  find('[data-which]').hidden = !shown.dimensions;
  slider.closest('label')!.hidden = shown.dimensions;
  for (const button of which) button.setAttribute('aria-pressed', String(button.dataset.dimensionGroup === shown.group));
  for (const row of all('[data-legend] [data-of]')) row.hidden = row.dataset.of !== shown.group;
  for (const chip of chips) {
    const { system } = chip.dataset;
    chip.setAttribute('aria-pressed', String(system ? shown.systems.includes(system) : !shown.systems.length));
    chip.hidden = !!system && !here.some((id) => partById.get(id)!.solid && partById.get(id)!.system === system);
  }
}

/** The same facts as in the parts list, next to the robot. */
function showPart(id: string | null): void {
  panel.hidden = !id;
  if (!id) return;
  const { name, system } = partById.get(id)!;
  find('[data-part-name]').textContent = name;
  find('[data-part-system]').textContent = systemName(system);
  const facts = document.querySelector(`#part-${id} .part-details`)!.cloneNode(true);
  find('[data-part-body]').replaceChildren(facts);
  panel.scrollTop = 0;
}

let before = { config: '', part: null as string | null };
store.subscribe(({ config, part }) => {
  const here = configById(store.catalog, config).parts;
  for (const link of document.querySelectorAll<HTMLAnchorElement>('[data-drawing-part]')) link.href = at('drawings/') + format({ config, part: link.dataset.drawingPart }, langQuery());
  for (const item of items) {
    item.hidden = !here.includes(item.dataset.part!);
    item.open = item.dataset.part === part;
  }
  for (const group of groups) {
    const present = [...group.querySelectorAll<HTMLElement>('details[data-part]')].filter((item) => !item.hidden);
    group.hidden = !present.length;
    group.querySelector('[data-count]')!.textContent = count(present.length);
    // A chosen part is in sight in the list too, on a phone where the groups start closed
    if (present.some((item) => item.dataset.part === part)) group.querySelector<HTMLDetailsElement>('[data-group]')!.open = true;
  }
  // What is isolated has to keep something to show, and a chosen part has to be visible
  shown.systems = shown.systems.filter((system) => here.some((id) => partById.get(id)!.system === system));
  if (part && part !== before.part && shown.systems.length && !shown.systems.includes(partById.get(part)!.system)) shown.systems = [];
  if (part !== before.part || config !== before.config) showPart(part);
  if (part !== before.part && before.config) say(part ? `${partById.get(part)!.name} selected.` : 'No part selected.');
  before = { config, part };
  refresh();
});

slider.addEventListener('input', () => {
  shown.explode = slider.valueAsNumber / 100;
  refresh();
});
const sayDimensions = () => say(`${dimensionsOf(shown.group).map((d) => `${d.label} ${d.value} ${d.unit}, ${d.status}`).join('. ')}.`);
rulers.addEventListener('click', () => {
  shown.dimensions = !shown.dimensions;
  if (shown.dimensions) shown.explode = 0;
  if (shown.dimensions) sayDimensions();
  else say('Dimensions hidden.');
  refresh();
});
for (const button of which) button.addEventListener('click', () => {
  shown.group = button.dataset.dimensionGroup!;
  sayDimensions();
  refresh();
});
for (const chip of chips) {
  const { system } = chip.dataset;
  if (system) chip.querySelector('i')!.style.background = `var(--oni-system-${system})`;
  chip.addEventListener('click', () => {
    if (!system) shown.systems = [];
    else if (shown.systems.includes(system)) shown.systems = shown.systems.filter((s) => s !== system);
    else shown.systems = [...shown.systems, system];
    const { part } = store.get();
    if (part && shown.systems.length && !shown.systems.includes(partById.get(part)!.system)) store.set({ part: null });
    say(shown.systems.length ? `Showing only ${shown.systems.map(systemName).join(', ')}.` : 'Showing all parts.');
    refresh();
  });
}
for (const button of all('[data-look]')) button.addEventListener('click', () => view?.look(button.dataset.look as Look));
for (const button of all('[data-zoom]')) button.addEventListener('click', () => view?.zoom(button.dataset.zoom === 'in' ? 1.4 : 1 / 1.4));
find('[data-close]').addEventListener('click', () => {
  store.set({ part: null });
  root.querySelector<HTMLElement>('canvas')?.focus({ preventScroll: true });
});
panel.addEventListener('keydown', (event) => { if (event.key === 'Escape') find('[data-close]').click(); });

// Full screen on a phone: a fixed layer and not the Fullscreen API, which an iPhone does not have. There the canvas takes every finger
const full = find<HTMLButtonElement>('[data-full]');
function fullScreen(on: boolean): void {
  root.toggleAttribute('data-full', on);
  full.setAttribute('aria-pressed', String(on));
  full.setAttribute('aria-label', on ? 'Close full screen' : 'Full screen');
  full.textContent = on ? '×' : '⤢';
  const canvas = root.querySelector<HTMLElement>('canvas');
  if (canvas) canvas.style.touchAction = on ? 'none' : 'pan-y'; // the same as gestures.ts sets on the page
}
full.addEventListener('click', () => fullScreen(!root.hasAttribute('data-full')));
document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && root.hasAttribute('data-full')) fullScreen(false); });
// Wider than a phone the button is hidden: never stay in full screen there, after a turn of the phone for example
matchMedia('(min-width: 60rem)').addEventListener('change', (event) => { if (event.matches) fullScreen(false); });

// The list of parts opens the part that is chosen, and only that one
for (const item of items) {
  const summary = item.querySelector('summary')!;
  summary.addEventListener('click', (event) => {
    event.preventDefault();
    const place = summary.getBoundingClientRect().top, id = item.dataset.part!;
    store.set({ part: store.get().part === id ? null : id });
    scrollBy({ top: summary.getBoundingClientRect().top - place, behavior: 'instant' }); // another one may have closed above it
  });
  item.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || !item.open) return;
    summary.focus({ preventScroll: true }); // a link inside it would take the focus along when it closes
    store.set({ part: null });
  });
}

/** Shows a message over the drawing, with a way to try again if that can help. */
function fail(text: string, retry: boolean): void {
  root.dataset.state = 'failed';
  view = null;
  setEnabled(false);
  const notice = find<HTMLTemplateElement>('[data-notice]').content.firstElementChild!.cloneNode(true) as HTMLElement;
  notice.textContent = `${text} `;
  if (retry) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = 'Try again';
    button.addEventListener('click', () => void start());
    notice.append(button);
  }
  find('[data-message]').replaceChildren(notice);
}
function setEnabled(on: boolean): void {
  controls.disabled = !on;
  for (const button of all<HTMLButtonElement>('[data-zoom]')) button.disabled = !on;
}

async function start(): Promise<void> {
  // Asked before the view is made, because it is no use without. The view keeps this canvas and its context: a second one costs time.
  // These are the attributes of the view's renderer (robot-view.ts); the first request for a context sets them
  const canvas = document.createElement('canvas');
  if (!canvas.getContext('webgl2', { antialias: true, alpha: true, powerPreference: 'low-power' })) return fail('This browser cannot show the robot in 3D. This is a drawing of it without modules. The numbers, the parts and the files on this page are complete.', false);
  root.dataset.state = 'loading';
  find('[data-message]').replaceChildren();
  try {
    const { createView } = await loading;
    view = await createView({
      canvas,
      host: find('[data-view]'),
      frame: find('[data-frame]'),
      label: `${robot.name} ${robot.version.toUpperCase()}, 3D model`,
      describedBy: 'view-help',
      model: root.dataset.model!,
      parts: parts.parts,
      dimensions: robot.dimensions,
      dimensionLabels: robot.dimensions.map((d) => find(`[data-dimension=${d.id}]`)),
      partLabel: find('[data-part-label]'),
      nameOf: (id) => partById.get(id)!.name,
      onPick: (part) => store.set({ part }),
      onLost: () => fail('The 3D view has stopped.', true),
    });
    refresh();
    setEnabled(true);
    root.dataset.state = 'ready';
  } catch (error) {
    console.warn(error);
    loading = load(); // for "Try again"
    fail('The 3D model could not be loaded.', true);
  }
}

// The text and the drawing come first
new IntersectionObserver(([entry], observer) => {
  if (!entry.isIntersecting) return;
  observer.disconnect();
  if ('requestIdleCallback' in window) requestIdleCallback(() => void start(), { timeout: 1000 });
  else setTimeout(() => void start(), 200);
}).observe(find('[data-view]'));
// A page that the browser keeps for Back keeps its view too
addEventListener('pagehide', (event) => { if (!event.persisted) view?.dispose(); });

// For tests (tests/robot.spec.ts). Read only: nothing here changes the page
Object.defineProperty(root, 'robotView', {
  value: Object.freeze({
    get visibleParts() { return view?.visibleParts ?? []; },
    get selected() { return store.get().part; },
    get moving() { return view?.moving ?? false; },
    get frames() { return view?.frames ?? 0; },
    get extent() { return view?.extent ?? null; },
    pointOf: (part: string) => view?.pointOf(part) ?? null,
  }),
});
