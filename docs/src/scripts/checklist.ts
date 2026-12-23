// The boxes of the checklists of connections (components/build/Checklist.astro and TableList.astro, which share them): they stay ticked in this browser, and nothing is sent.
// Without storage the page works, and is empty again after a reload. On paper the boxes are there to tick with a pen.

const KEY = 'oniri-connections:'; // never change it once people have used the page
const boxes = [...document.querySelectorAll<HTMLInputElement>('[data-tick]')];
const count = document.querySelector<HTMLElement>('[data-count]')!, tools = document.querySelector<HTMLElement>('[data-tools]')!;

const keep = (name: string, value?: boolean): boolean => {
  try {
    if (value === undefined) return localStorage.getItem(KEY + name) !== null;
    if (value) localStorage.setItem(KEY + name, '1');
    else localStorage.removeItem(KEY + name);
  } catch { /* no storage here */ }
  return false;
};
const say = () => {
  const lists = [...document.querySelectorAll<HTMLElement>('[data-checklist]')];
  count.textContent = `Ticked: ${lists.map((list) => {
    const all = [...list.querySelectorAll<HTMLInputElement>('[data-tick]')];
    return `${all.filter((box) => box.checked).length} of ${all.length} ${list.dataset.name}`;
  }).join(', ')}.`;
  tools.hidden = !lists.length;
};

for (const box of boxes) {
  box.checked = keep(box.dataset.tick!);
  box.addEventListener('change', () => {
    keep(box.dataset.tick!, box.checked);
    for (const same of boxes) if (same.dataset.tick === box.dataset.tick) same.checked = box.checked; // a wire that is in both sets of the short list
    say();
  });
}
document.querySelector('[data-print-list]')!.addEventListener('click', () => print());
document.querySelector('[data-clear-list]')!.addEventListener('click', () => {
  if (!confirm(document.querySelector('[data-fill]') ? 'Take every tick off this page, and empty every field?' : 'Take every tick off this page?')) return;
  for (const box of boxes) { box.checked = false; keep(box.dataset.tick!, false); }
  document.dispatchEvent(new Event('empty-list')); // the fields of table-list.ts, where there are any
  say();
});
say();
