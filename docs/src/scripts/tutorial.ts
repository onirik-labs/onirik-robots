// A tutorial of components/tutorial/Tutorial.astro: one step at a time, with Back and Next, the keyboard, and a link to every step.
// Next always works: the numbers only help a person keep track, and never stop them.
// A filter shows the steps of one trade; steps with power or danger stay in it.

const root = document.querySelector<HTMLElement>('[data-tutorial]')!;
const all = <T extends HTMLElement>(selector: string, from: ParentNode = root) => [...from.querySelectorAll<T>(selector)];
const one = <T extends HTMLElement>(selector: string, from: ParentNode = root) => from.querySelector<T>(selector)!;
const steps = all('[data-step]').map((element) => ({
  element,
  at: element.dataset.step!,
  heading: one('h2', element),
  power: element.hasAttribute('data-power'),
  safety: element.hasAttribute('data-safety'),
  trades: element.dataset.trades!.split('|'),
}));
const store = root.dataset.store!;
/** The title as it shows: in the language that is chosen. */
const title = (heading: HTMLElement) => [...heading.childNodes].filter((node) => !(node instanceof HTMLElement && node.hidden)).map((node) => node.textContent).join('').trim().replace(/\s+/g, ' ');
const NUMBER = `oniri-${store}:`, TRADE = `oniri-${store}-trade`;
const say = one('[data-say]'), back = one<HTMLButtonElement>('[data-back]'), next = one<HTMLButtonElement>('[data-next]');
const cut = root.querySelector<HTMLElement>('[data-cut]');
let now = 0, trade = '';
const links = all('[data-to]'); // one for each step, in their order

/** What the browser keeps. Without storage the page works, and is empty again after a reload. */
const keep = (key: string, value?: string): string | null => {
  try {
    if (value === undefined) return localStorage.getItem(key);
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
  } catch { /* no storage here */ }
  return null;
};

/** A step that the filter shows. */
const shown = (index: number) => (!trade || steps[index]!.safety || steps[index]!.trades.includes(trade));
const after = (index: number, way: 1 | -1) => {
  for (let i = index + way; i >= 0 && i < steps.length; i += way) if (shown(i)) return i;
  return -1;
};
function show() {
  const following = after(now, 1);
  for (const [index, step] of steps.entries()) {
    step.element.toggleAttribute('data-open', index === now);
    const link = links[index]!;
    link.toggleAttribute('aria-current', index === now);
    link.parentElement!.hidden = !shown(index);
  }
  // The number of a step can be 3a or 11b, so "Step 3a of 11b" says little: its place among the steps that show says how far one is
  const here = steps.filter((_, index) => shown(index));
  one('[data-where]').textContent = `Step ${steps[now]!.at} · ${here.indexOf(steps[now]!) + 1} of ${here.length}`;
  if (cut) cut.hidden = !steps[now]!.power;
  back.disabled = after(now, -1) < 0;
  next.textContent = following < 0 ? 'End of the steps' : `Next: ${title(steps[following]!.heading)}`;
  next.disabled = following < 0;
  say.textContent = '';
}

function open(index: number, focus = true) {
  now = Math.min(Math.max(index, 0), steps.length - 1);
  show();
  if (!focus) return;
  one('h2', steps[now]!.element).focus({ preventScroll: true });
  steps[now]!.element.scrollIntoView({ block: 'start', behavior: 'instant' });
}
function go(index: number) {
  if (index < 0 || index >= steps.length) return;
  history.pushState(null, '', `#step-${steps[index]!.at}`);
  open(index);
}
function forward() {
  go(after(now, 1));
}
/** The step of an address. An old link to a step of the grey blocks, which are gone (owner, 2026-12-17), opens the step with its number.
 * So does an old link to a wiring step from before W0 to W17 (owner, 2026-12-17): #step-4 opens W4. */
const find = (hash: string) => {
  const at = hash.replace(/^#step-/, '').replace(/-blocks$/, '');
  const index = steps.findIndex((step) => step.at === at);
  return index >= 0 ? index : steps.findIndex((step) => step.at === `W${at}`);
};
const asked = () => (location.hash.startsWith('#step-') ? find(location.hash) : -1);
/** An old link to a step that another page has now: go there. */
const moved = () => {
  const link = location.hash && root.querySelector<HTMLAnchorElement>(`[data-moved] [id="${CSS.escape(location.hash.slice(1))}"] a`);
  if (link) location.replace(link.href);
};

back.addEventListener('click', () => go(after(now, -1)));
next.addEventListener('click', forward);
addEventListener('popstate', () => { moved(); open(asked() < 0 ? 0 : asked()); });
root.addEventListener('click', (event) => {
  const link = (event.target as Element).closest<HTMLAnchorElement>('a[href^="#step-"]');
  if (!link) return;
  event.preventDefault();
  link.closest('details')?.removeAttribute('open');
  go(find(link.hash));
});
addEventListener('keydown', (event) => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || (event.target as Element).closest?.('input, pre, dialog, button, summary, starlight-menu-button, site-search')) return;
  if (event.key === 'ArrowRight') forward();
  if (event.key === 'ArrowLeft') go(after(now, -1));
});

for (const input of all<HTMLInputElement>('[data-number]')) {
  input.value = keep(NUMBER + input.dataset.number) ?? '';
  input.addEventListener('input', () => {
    keep(NUMBER + input.dataset.number, input.value);
    for (const same of all<HTMLInputElement>(`[data-number="${input.dataset.number}"]`)) if (same !== input) same.value = input.value; // the same field in another step
  });
}

const filter = (choice: string) => {
  trade = choice;
  for (const button of all('[data-trade-choice]')) button.setAttribute('aria-pressed', String(button.dataset.tradeChoice === choice));
  if (!shown(now)) now = Math.max(after(now, 1), after(now, -1), 0);
  show();
};
for (const button of all('[data-trade-choice]')) button.addEventListener('click', () => { filter(button.dataset.tradeChoice!); keep(TRADE, trade); });

/** English or Spanish, the same for every tutorial. Without JavaScript the English shows. */
const LANG = 'oniri-tutorial-lang';
const speak = (lang: string) => {
  for (const text of all('[data-es]')) text.hidden = lang !== 'es';
  for (const text of all('[data-en]')) text.hidden = lang === 'es';
  for (const button of all('[data-lang]')) button.setAttribute('aria-pressed', String(button.dataset.lang === lang));
};
for (const button of all('button[data-lang]')) button.addEventListener('click', () => { speak(button.dataset.lang!); keep(LANG, button.dataset.lang === 'es' ? 'es' : ''); show(); });
speak(keep(LANG) === 'es' ? 'es' : 'en');

for (const button of all('[data-copy]')) {
  if (!navigator.clipboard) break; // only on https and on this computer
  button.hidden = false;
  button.addEventListener('click', async () => {
    await navigator.clipboard.writeText(one('code', button.parentElement!).textContent!);
    button.textContent = 'Copied';
    setTimeout(() => (button.textContent = 'Copy'), 1500);
  });
}

one('[data-print]').addEventListener('click', () => print());
// The guides of the table have no numbers, so no button either
one('[data-clear]')?.addEventListener('click', () => {
  if (!confirm('Empty all numbers of this page, and go back to the first step?')) return;
  for (const input of all<HTMLInputElement>('[data-number]')) { input.value = ''; keep(NUMBER + input.dataset.number, ''); }
  go(0);
});

moved();
for (const part of all('[data-top], [data-bar], [data-tools], [data-filter], [data-langs]')) part.hidden = false;
root.dataset.ready = '';
const kept = keep(TRADE) ?? '';
if (root.querySelector(`[data-trade-choice="${kept}"]`)) trade = kept;
filter(trade);
open(asked() < 0 ? 0 : asked(), asked() >= 0);
