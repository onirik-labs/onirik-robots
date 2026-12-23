// Writes dist/_headers from public/_headers: {script-hashes}, {handler-hashes} and {style-hashes} become the hashes of the inline scripts,
// handlers such as onclick, and styles of the built pages. Run it again when pages are added to dist: rustdoc has two handlers.
import { createHash } from 'node:crypto';
import { globSync, readFileSync, writeFileSync } from 'node:fs';

// Limits of Cloudflare: it ignores a line or a rule that goes over them, and the site would lose its policy without a word
const MAX_LINE = 2000, MAX_RULES = 100;
const docs = new URL('..', import.meta.url).pathname;

const entities = { '&amp;': '&', '&quot;': '"', '&#34;': '"', '&#38;': '&', '&#39;': "'", '&lt;': '<', '&gt;': '>' };
const hash = (text) => `'sha256-${createHash('sha256').update(text).digest('base64')}'`;
const decode = (attribute) => attribute.replace(/&#?\w+;/g, (e) => entities[e] ?? e);
const scripts = new Set(), handlers = new Set(), styles = new Set();
for (const page of globSync('dist/**/*.html', { cwd: docs })) {
  const html = readFileSync(docs + page, 'utf8');
  for (const [, attributes, body] of html.matchAll(/<script\b([^>]*)>(.*?)<\/script>/gs)) {
    if (!/\ssrc=/.test(attributes) && !/type="application\//.test(attributes)) scripts.add(hash(body));
  }
  const markup = html.replace(/<script\b.*?<\/script>/gs, '');
  for (const [, body] of markup.matchAll(/<style\b[^>]*>(.*?)<\/style>/gs)) styles.add(hash(body));
  for (const [, value] of markup.matchAll(/<[a-z][^<>]*?\sstyle="([^"]*)"/g)) styles.add(hash(decode(value)));
  for (const [, value] of markup.matchAll(/<[a-z][^<>]*?\son[a-z]+="([^"]*)"/g)) handlers.add(hash(decode(value)));
}

const text = Object.entries({ script: scripts, handler: handlers, style: styles })
  .reduce((all, [kind, found]) => all.replaceAll(`{${kind}-hashes}`, [...found].sort().join(' ')), readFileSync(`${docs}public/_headers`, 'utf8'));
const lines = text.split('\n');
const long = lines.filter((line) => line.length > MAX_LINE);
if (long.length) throw new Error(`_headers: a line has ${long[0].length} characters, the limit is ${MAX_LINE}. Move inline styles or scripts of a page to a file.`);
if (lines.filter((line) => line.startsWith('/')).length > MAX_RULES) throw new Error(`_headers: more than ${MAX_RULES} rules`);
writeFileSync(`${docs}dist/_headers`, text);
console.log(`dist/_headers: ${scripts.size} script, ${handlers.size} handler and ${styles.size} style hashes, longest line ${Math.max(...lines.map((l) => l.length))} of ${MAX_LINE} characters`);
