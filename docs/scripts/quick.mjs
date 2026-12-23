// The specs for make docs-test-quick: SPECS=build,motor-test names them; without it, they follow what changed since this branch left
// origin/main, with the work not committed yet. Prints the arguments for Playwright on stdout, and what it chose on stderr.
import { execFileSync } from 'node:child_process';
import { readdirSync } from 'node:fs';

const specs = readdirSync(new URL('../tests', import.meta.url)).filter((f) => f.endsWith('.spec.ts')).map((f) => f.slice(0, -'.spec.ts'.length));
const ALIAS = { wire: 'build', wiring: 'build', 'fit-': 'build', 'first-power': 'build', 'table-tests': 'motor-test' }; // the pages that a spec of another name tests
const git = (...args) => execFileSync('git', args, { encoding: 'utf8' }).split('\n').filter(Boolean);

function changed() {
  const base = git('merge-base', 'HEAD', 'origin/main')[0];
  return [...new Set([...git('diff', '--name-only', base), ...git('ls-files', '--others', '--exclude-standard')])];
}

/** The specs of one changed file, or null when nothing names it: then every spec runs. */
function of(file) {
  const name = file.slice(file.lastIndexOf('/') + 1).toLowerCase();
  const test = /^docs\/tests\/(.+)\.spec\.ts$/.exec(file);
  if (test) return [test[1]];
  const found = specs.filter((spec) => name.includes(spec));
  for (const [word, spec] of Object.entries(ALIAS)) if (name.includes(word) && specs.includes(spec)) found.push(spec);
  return found.length ? found : null;
}

let chosen, why;
if (process.env.SPECS) {
  chosen = process.env.SPECS.split(',').map((s) => s.trim()).filter(Boolean);
  const unknown = chosen.filter((s) => !specs.includes(s));
  if (unknown.length) { console.error(`docs-test-quick: no spec ${unknown.join(', ')}; there are ${specs.join(', ')}`); process.exit(2); }
  why = 'SPECS';
} else {
  const files = changed(), unmapped = files.filter((f) => of(f) === null);
  chosen = unmapped.length ? specs : [...new Set(files.flatMap((f) => of(f)))].sort();
  why = unmapped.length ? `every spec, because nothing names ${unmapped.slice(0, 3).join(', ')}${unmapped.length > 3 ? ` and ${unmapped.length - 3} more` : ''}` : `${files.length} changed files`;
}
if (!chosen.length) { console.error('docs-test-quick: nothing changed that a spec tests'); process.exit(0); }
console.error(`docs-test-quick: ${chosen.join(' ')} (${why}), desktop only`);
// modules.spec.ts runs on the site with the example modules, in its own project
const projects = [...(chosen.some((s) => s !== 'modules') ? ['--project=desktop'] : []), ...(chosen.includes('modules') ? ['--project=modules, desktop'] : [])];
console.log([...chosen.map((s) => `tests/${s}.spec.ts`), ...projects].map((a) => `'${a}'`).join(' '));
