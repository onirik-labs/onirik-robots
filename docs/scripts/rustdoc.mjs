// The page of a trait asks for a list of what implements it, and rustdoc writes that file only if there is something in it. An empty file
// instead of a missing one: the browser reports no error. Run it when the output of rustdoc is in dist/api.
import { existsSync, globSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';

const docs = new URL('..', import.meta.url).pathname;
for (const page of globSync('dist/api/**/*.html', { cwd: docs })) {
  for (const [, src] of readFileSync(docs + page, 'utf8').matchAll(/<script\b[^>]*\ssrc="([^"]*\/trait\.impl\/[^"]+\.js)"/g)) {
    const file = join(docs, dirname(page), src);
    if (existsSync(file)) continue;
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, '// Nothing implements this trait yet\n');
    console.log(`${file.slice(docs.length)}: empty, because nothing implements this trait yet`);
  }
}
