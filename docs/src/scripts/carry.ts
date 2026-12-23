// Links that take along what the URL of this page says: data-carry="config part lang", or fewer of them.
import { format } from './config-state.ts';
import { store } from './site.ts';

/** The language of the drawings as a query, or nothing for English. */
export const langQuery = (): string => (new URLSearchParams(location.search).get('lang') === 'es' ? 'lang=es' : '');

export function carry(): void {
  const { config, part } = store.get();
  for (const link of document.querySelectorAll<HTMLAnchorElement>('a[data-carry]')) {
    const { pathname, search, hash } = link, wanted = link.dataset.carry!.split(' ');
    link.setAttribute('href', pathname + format({ config, part: wanted.includes('part') ? part : null }, wanted.includes('lang') ? langQuery() : search) + hash);
  }
}
