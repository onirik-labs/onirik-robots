// The head of every documentation page. Starlight writes the title, the description and the canonical address; this adds what it leaves out.
import { defineRouteMiddleware } from '@astrojs/starlight/route-data';
import { SHARE, structured, twin } from './scripts/structured.ts';

export const onRequest = defineRouteMiddleware((context) => {
  const { entry, head, lastUpdated } = context.locals.starlightRoute;
  if (entry.id === '404') return;
  const url = new URL(context.url.pathname, context.site).href;
  const text = twin(context.url.pathname);
  head.push(
    { tag: 'meta', attrs: { property: 'og:image', content: SHARE.url } },
    { tag: 'meta', attrs: { property: 'og:image:width', content: SHARE.width } },
    { tag: 'meta', attrs: { property: 'og:image:height', content: SHARE.height } },
    { tag: 'meta', attrs: { property: 'og:image:alt', content: SHARE.alt } },
    { tag: 'script', attrs: { type: 'application/ld+json' }, content: structured({ title: entry.data.title, description: entry.data.description, url, article: true, updated: lastUpdated }) },
  );
  if (text) head.push({ tag: 'link', attrs: { rel: 'alternate', type: 'text/markdown', href: text } });
});
