// A tap on a picture or a photo of a step opens all those of the step over the whole screen: swipe, the arrows or the arrow keys go to the next one.
// Without JavaScript a photo is a plain link to its file.
const dialog = document.querySelector<HTMLDialogElement>('[data-gallery]')!;
const strip = dialog.querySelector<HTMLElement>('[data-strip]')!, count = dialog.querySelector<HTMLElement>('[data-count]')!;
const back = dialog.querySelector<HTMLButtonElement>('[data-before]')!, next = dialog.querySelector<HTMLButtonElement>('[data-after]')!;
let now = 0;

const say = () => {
  const { length } = strip.children;
  count.textContent = `${now + 1} of ${length}`;
  back.disabled = now === 0;
  next.disabled = now === length - 1;
};
const go = (index: number, smooth = true) => {
  now = Math.max(0, Math.min(strip.children.length - 1, index));
  strip.scrollTo({ left: now * strip.clientWidth, behavior: smooth && !matchMedia('(prefers-reduced-motion: reduce)').matches ? 'smooth' : 'instant' });
  say();
};
/** A slide: the photo itself, not the small copy of the page, or the drawing. */
const slide = (figure: HTMLElement): HTMLElement => {
  const copy = document.createElement('figure'), link = figure.querySelector<HTMLAnchorElement>('a'), small = figure.querySelector('img');
  if (link && small) {
    const image = new Image();
    image.src = link.href;
    image.alt = small.alt;
    image.loading = 'lazy';
    copy.append(image);
  } else {
    copy.className = 'picture'; // the colours of the drawings, styles/pictures.css
    copy.append(figure.querySelector('svg')!.cloneNode(true));
  }
  const words = figure.querySelector('figcaption')?.textContent;
  if (words) copy.append(Object.assign(document.createElement('figcaption'), { textContent: words }));
  return copy;
};

document.addEventListener('click', (event) => {
  const figure = (event.target as Element).closest<HTMLElement>('.pictures figure');
  if (!figure || event.ctrlKey || event.metaKey || event.shiftKey) return;
  const all = [...figure.closest('.pictures')!.querySelectorAll<HTMLElement>('.frame, .photo')];
  if (!all.includes(figure)) return;
  event.preventDefault();
  strip.replaceChildren(...all.map(slide));
  dialog.showModal();
  go(all.indexOf(figure), false);
});
back.addEventListener('click', () => go(now - 1));
next.addEventListener('click', () => go(now + 1));
strip.addEventListener('scrollend', () => { now = Math.round(strip.scrollLeft / strip.clientWidth); say(); });
addEventListener('resize', () => { if (dialog.open) go(now, false); });
dialog.addEventListener('keydown', (event) => {
  if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
  event.preventDefault();
  go(now + (event.key === 'ArrowRight' ? 1 : -1));
});
dialog.querySelector('[data-close]')!.addEventListener('click', () => dialog.close());
dialog.addEventListener('close', () => strip.replaceChildren());
