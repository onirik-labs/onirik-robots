// The fields of the checklists of the table (components/build/TableList.astro). A number is kept by the name of its value, so it is written once.

const NUMBER = 'oniri-motor-test:'; // never change it once people have used the page
const fields = [...document.querySelectorAll<HTMLInputElement>('[data-fill]')];
const keep = (key: string, value?: string): string => {
  try {
    if (value === undefined) return localStorage.getItem(NUMBER + key) ?? '';
    if (value) localStorage.setItem(NUMBER + key, value);
    else localStorage.removeItem(NUMBER + key);
  } catch { /* no storage here */ }
  return value ?? '';
};
for (const input of fields) {
  input.value = keep(input.dataset.fill!);
  input.addEventListener('input', () => {
    keep(input.dataset.fill!, input.value.trim());
    for (const same of fields) if (same !== input && same.dataset.fill === input.dataset.fill) same.value = input.value; // the same value in another place of the list
  });
}
document.addEventListener('empty-list', () => { for (const input of fields) input.value = keep(input.dataset.fill!, ''); });
