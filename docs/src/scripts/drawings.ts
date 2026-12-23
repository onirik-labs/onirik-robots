// The page with the drawings: which sheet, which language, which part. The URL holds all three, so a link can be sent to a workshop:
// ?sheet=<id>&lang=es&config=<id>&part=<id>. site.ts keeps config and part, as on every page.
import { carry, langQuery } from './carry.ts';
import { configById, configWith, format } from './config-state.ts';
import { DOUBLE, drawingView } from './drawing-view.ts';
import { at } from './paths.ts';
import { store } from './site.ts';

const find = <T extends Element = HTMLElement>(selector: string, inside: ParentNode = document) => inside.querySelector<T>(selector)!;
const all = <T extends Element = HTMLElement>(selector: string, inside: ParentNode = document) => [...inside.querySelectorAll<T>(selector)];
const viewer = find('#viewer'), stage = find('#stage'), full = find<HTMLDialogElement>('#full'), failed = find('.failed', viewer);
const links = new Map(all<HTMLAnchorElement>('[data-sheet]', viewer).map((link) => [link.dataset.sheet!, link]));
const cards = new Map(all('[data-card]', viewer).map((card) => [card.dataset.card!, card]));
const fit = find('[data-fit]', viewer), smaller = find('[data-zoom^="0"]', viewer);

type Lang = 'en' | 'es';
const asked = () => {
  const query = new URLSearchParams(location.search), sheet = query.get('sheet');
  return { lang: (query.get('lang') === 'es' ? 'es' : 'en') as Lang, sheet: sheet && links.has(sheet) ? sheet : null };
};
/** The text of an element in one language: its name is there in both. */
const words = (element: Element, lang: Lang) => {
  const copy = element.cloneNode(true) as Element;
  for (const other of copy.querySelectorAll(lang === 'es' ? '.en' : '.es')) other.remove();
  return copy.textContent!.trim();
};

let { lang } = asked();
let sheet = '', shown = ''; // what was asked for, and the file that is in the window
let place: string | null = null; // a small part that is not in the part list, so not in the URL either
const chosen = () => place ?? store.get().part;

/** Keeps sheet and lang in the URL, beside config and part. */
function write(change: Record<string, string | null>): void {
  const query = new URLSearchParams(location.search);
  for (const [name, value] of Object.entries(change)) value ? query.set(name, value) : query.delete(name);
  history.replaceState(history.state, '', `${location.pathname}${query.size ? `?${query}` : ''}${location.hash}`);
  carry(); // the language is for the links too
  toRobot();
}

/** The links of the cards to the 3D view. A part of a module needs a configuration that has it. */
function toRobot(): void {
  const { config, part } = store.get();
  for (const link of all<HTMLAnchorElement>('[data-on-robot]', viewer)) {
    const module = cards.get(link.dataset.onRobot!)!.dataset.module;
    link.href = at('') + format({ config: module && link.dataset.onRobot !== part ? `${store.catalog.configs.default}-${module}` : config, part: link.dataset.onRobot }, langQuery());
  }
}

let soon = 0; // a tap waits before the page moves to the card, because a second tap can follow and means: larger
const view = drawingView(stage, {
  pick: (part) => choose(part, true),
  zoomed(now) {
    clearTimeout(soon);
    for (const button of [fit, smaller]) button.setAttribute('aria-disabled', String(!now));
  },
});

const files = new Map<string, Promise<SVGSVGElement>>();
function load(file: string): Promise<SVGSVGElement> {
  if (!files.has(file)) files.set(file, (async () => {
    const response = await fetch(file);
    if (!response.ok) throw new Error(`${file}: ${response.status}`);
    const svg = new DOMParser().parseFromString(await response.text(), 'image/svg+xml').documentElement;
    if (!(svg instanceof SVGSVGElement)) throw new Error(`${file}: no drawing`);
    return document.importNode(svg, true);
  })());
  return files.get(file)!;
}

/** The sheet in this language, with parts that one can tap and reach with the keyboard. */
async function draw(): Promise<void> {
  const link = links.get(sheet)!, file = lang === 'es' ? link.dataset.es! : link.getAttribute('href')!, same = stage.dataset.shows === sheet;
  shown = file;
  stage.setAttribute('aria-busy', 'true');
  try {
    const svg = await load(file);
    if (shown !== file) return; // somebody chose another one meanwhile
    svg.removeAttribute('width');
    svg.removeAttribute('height');
    svg.querySelector('title')?.remove(); // the browser would show it as a label under the pointer
    svg.setAttribute('role', 'presentation'); // a picture has no buttons; the window around it has the name
    stage.setAttribute('aria-label', words(find('[data-title]', link), lang));
    for (const part of all<SVGGElement>('[data-part]', svg)) {
      part.setAttribute('role', 'button');
      part.setAttribute('tabindex', '0');
      part.setAttribute('aria-label', words(find('h3', cards.get(part.dataset.part!)!), lang));
    }
    const whole = svg.dataset.whole ?? (svg.dataset.whole = svg.getAttribute('viewBox')!); // the window changes it
    svg.setAttribute('viewBox', whole);
    view.show(svg, same);
    stage.dataset.shows = sheet;
    failed.hidden = true;
    mark();
  } catch (error) {
    files.delete(file);
    if (shown !== file) return;
    console.warn(error);
    stage.replaceChildren();
    delete stage.dataset.shows;
    failed.hidden = false;
  } finally {
    if (shown === file) stage.removeAttribute('aria-busy');
  }
}

function open(id: string, scroll = true): void {
  if (id === sheet) return;
  sheet = id;
  for (const [name, link] of links) name === id ? link.setAttribute('aria-current', 'true') : link.removeAttribute('aria-current');
  for (const about of all('[data-about]', viewer)) about.hidden = about.dataset.about !== id;
  if (scroll) links.get(id)!.scrollIntoView({ block: 'nearest', inline: 'center' });
  void draw();
}

/** The part that this sheet marks for the chosen one: itself, or an equal one. */
function marked(): { id: string | null; twin: boolean } {
  const id = chosen(), here = (part: string) => !!stage.querySelector(`[data-part="${part}"]`);
  if (!id || here(id)) return { id, twin: false };
  const twin = cards.get(id)!.dataset.like!.split(' ').find((part) => part && here(part));
  return { id: twin ?? null, twin: !!twin };
}
function mark(): void {
  const { id, twin } = marked(), now = chosen();
  for (const part of all<SVGGElement>('[data-part]', stage)) part.setAttribute('aria-pressed', String(part.dataset.part === id));
  viewer.toggleAttribute('data-chosen', !!now);
  for (const [name, card] of cards) card.hidden = name !== now;
  if (!now) return;
  const card = cards.get(now)!, home = card.querySelector<HTMLElement>('[data-open-sheet]');
  find('.twin', card).hidden = !twin;
  if (home) home.hidden = home.dataset.openSheet === sheet;
}

/** null: nothing is chosen any more. near: bring its card into the window, for a tap on a phone, where it is below the drawing. */
function choose(id: string | null, near = false): void {
  const part = store.catalog.parts.parts.some((p) => p.id === id) ? id : null;
  place = part ? null : id;
  const { config } = store.get();
  if (part && !configById(store.catalog, config).parts.includes(part)) {
    // A part of a module is only in a configuration that has the module
    const { modules } = configById(store.catalog, config), wanted = configWith(store.catalog, [...modules, cards.get(part)!.dataset.module!]);
    store.set({ config: wanted!, part });
  } else store.set({ part });
  mark(); // the store says nothing when only the place changed
  clearTimeout(soon);
  if (id && near) soon = window.setTimeout(() => cards.get(id)!.scrollIntoView({ block: 'nearest' }), DOUBLE);
}

function speak(next: Lang): void {
  lang = next;
  document.documentElement.dataset.lang = lang;
  for (const link of all<HTMLAnchorElement>('[data-lang-choice]')) link.dataset.langChoice === lang ? link.setAttribute('aria-current', 'true') : link.removeAttribute('aria-current');
}

viewer.addEventListener('click', (event) => {
  const target = event.target as Element, on = (selector: string) => target.closest<HTMLElement>(selector);
  const plain = !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey; // otherwise the link opens in another tab
  const other = on('[data-sheet]')?.dataset.sheet ?? on('[data-open-sheet]')?.dataset.openSheet;
  if (other && plain) {
    event.preventDefault();
    open(other);
    write({ sheet: other });
    const id = chosen(), card = id ? cards.get(id)! : null;
    if (card && card.dataset.home !== other && !on('[data-open-sheet]')) choose(null); // a new sheet starts without a part that it does not show
  }
  if (on('[data-choose]')) {
    const id = on('[data-choose]')!.dataset.choose!;
    choose(id);
    find('h3', cards.get(id)!).focus(); // the list gives way to the card
  }
  if (on('[data-clear]')) {
    const id = chosen();
    choose(null);
    find<HTMLElement>(`[data-about="${sheet}"] [data-choose="${id}"]`, viewer)?.focus();
  }
  if (on('[data-zoom]')) view.zoom(Number(on('[data-zoom]')!.dataset.zoom));
  if (on('[data-fit]')) view.fit();
  if (on('[data-full]')) full.open ? full.close() : enlarge();
});
stage.addEventListener('keydown', (event) => {
  const part = (event.target as Element).closest<SVGGElement>('[data-part]');
  if (!part || (event.key !== 'Enter' && event.key !== ' ')) return;
  event.preventDefault();
  choose(part.dataset.part!, true);
});

for (const link of all<HTMLAnchorElement>('[data-see]')) link.addEventListener('click', (event) => {
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  const { see } = link.dataset, { home } = cards.get(see!)!.dataset;
  open(home!);
  write({ sheet: home! });
  choose(see!);
  viewer.scrollIntoView();
  find('h3', cards.get(see!)!).focus({ preventScroll: true });
});

// A dialog and not the Fullscreen API, which an iPhone does not have. It also gives Escape, and keeps the keyboard inside
const home = document.createComment('viewer');
function enlarge(): void {
  viewer.before(home);
  full.append(viewer);
  viewer.dataset.alone = '';
  full.showModal();
  view.setAlone(true);
  find('[data-full]', viewer).focus();
}
full.addEventListener('close', () => {
  home.replaceWith(viewer);
  delete viewer.dataset.alone;
  view.setAlone(false);
  find('[data-full]', viewer).focus();
});

for (const link of all<HTMLAnchorElement>('[data-lang-choice]')) link.addEventListener('click', (event) => {
  event.preventDefault();
  speak(link.dataset.langChoice as Lang);
  write({ lang: lang === 'en' ? null : lang });
  void draw();
});

// The page is complete without any of this
stage.tabIndex = 0;
stage.setAttribute('role', 'group');
for (const hidden of all('.tools, .panel', viewer)) hidden.hidden = false;
speak(lang);

function start(): void {
  const { part } = store.get(), own = part ? cards.get(part)!.dataset.home : null;
  open(asked().sheet ?? own ?? [...links.keys()][0], !!asked().sheet || !!own);
  // A part that no sheet shows: its line in the table, with its files or the reason why it has none
  if (part && !own) document.getElementById(part)?.scrollIntoView({ block: 'center' });
}
store.subscribe(({ config, part }) => {
  if (part) place = null;
  toRobot();
  for (const row of all('#parts-table tr[data-part]')) row.toggleAttribute('data-current', row.dataset.part === part);
  for (const card of all('[data-config]')) card.toggleAttribute('data-current', card.dataset.config === config);
  mark();
});
start();
addEventListener('popstate', () => {
  const next = asked();
  if (next.lang !== lang) {
    speak(next.lang);
    void draw();
  }
  if (next.sheet) open(next.sheet);
});
