// Every --oni-* variable that the site uses is defined. A missing one draws nothing and reports no error: the border of the safety box was gone that way.
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';

const root = join(import.meta.dirname, '../src');
const files = readdirSync(root, { recursive: true, encoding: 'utf8' }).filter((f) => /\.(astro|css|ts|mdx?)$/.test(f)).map((f) => [f, readFileSync(join(root, f), 'utf8')] as const);

test('every var(--oni-*) in docs/src is defined', () => {
  const defined = new Set(files.flatMap(([, text]) => [...text.matchAll(/(--oni-[a-z0-9-]+)\s*:/g)].map((m) => m[1])));
  const missing = files.flatMap(([file, text]) => [...text.matchAll(/var\((--oni-[a-z0-9-]+)(\$\{)?/g)].filter(([, name, template]) =>
    // var(--oni-system-${id}) is a family: one of its names is enough
    template ? ![...defined].some((d) => d.startsWith(name)) : !defined.has(name)).map(([, name]) => `${file}: ${name}`));
  assert.deepEqual(missing, []);
  assert.ok(defined.has('--oni-accent') && defined.has('--oni-wire-plus'), 'the definitions were found');
});
