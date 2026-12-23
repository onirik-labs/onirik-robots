// Serves dist at /robot/ with the headers of dist/_headers, as the host does: node scripts/serve.mjs <port>. For tests, on this machine only.
import { createReadStream, readFileSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join } from 'node:path';

const dist = new URL('../dist', import.meta.url).pathname, base = '/robot';
const types = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.json': 'application/json', '.txt': 'text/plain; charset=utf-8', '.md': 'text/markdown; charset=utf-8',
  '.xml': 'application/xml', '.wasm': 'application/wasm', '.woff2': 'font/woff2', '.glb': 'model/gltf-binary', '.png': 'image/png', '.webp': 'image/webp',
  '.pdf': 'application/pdf', '.dxf': 'image/vnd.dxf', '.step': 'model/step',
};

/** Rules of a _headers file: a line that starts a rule is a path, where * matches anything; the indented lines below it are its headers.
    `! Name` takes away a header that an earlier rule set, as on Cloudflare Pages. */
function rules(text) {
  const found = [];
  for (const line of text.split('\n').filter((l) => l.trim() && !l.trim().startsWith('#'))) {
    if (!/^\s/.test(line)) found.push({ path: new RegExp(`^${line.trim().split('*').map(RegExp.escape).join('.*')}$`), headers: [] });
    else if (line.trim().startsWith('!')) found.at(-1).headers.push([null, line.trim().slice(1).trim()]);
    else found.at(-1).headers.push([line.slice(0, line.indexOf(':')).trim(), line.slice(line.indexOf(':') + 1).trim()]);
  }
  return found;
}
const headers = rules(readFileSync(join(dist, '_headers'), 'utf8'));
const stat = (file) => statSync(file, { throwIfNoEntry: false });

// A test run that is killed cannot stop its server, so the server stops itself when the program that started it is gone
const parent = process.ppid;
setInterval(() => { if (process.ppid !== parent) process.exit(); }, 1000).unref();

const port = Number(process.argv[2]);
createServer((request, response) => {
  const url = new URL(request.url, 'http://localhost');
  for (const rule of headers) if (rule.path.test(url.pathname)) for (const [name, value] of rule.headers) name ? response.appendHeader(name, value) : response.removeHeader(value);
  const path = decodeURIComponent(url.pathname);
  const redirect = (to) => response.writeHead(307, { location: to + url.search }).end();
  if (path === base) return redirect(`${base}/`);
  // URL has already resolved every "..", but an encoded slash can bring one back
  if (!path.startsWith(`${base}/`) || path.includes('..') || path === `${base}/_headers`) return response.writeHead(404).end('not here');
  let file = join(dist, path.slice(base.length)), status = 200;
  if (stat(file)?.isDirectory()) {
    if (!path.endsWith('/')) return redirect(`${path}/`);
    file = join(file, 'index.html');
  }
  if (!stat(file)?.isFile()) [file, status] = [join(dist, '404.html'), 404];
  response.writeHead(status, { 'content-type': types[extname(file)] ?? 'application/octet-stream' });
  createReadStream(file).pipe(response);
}).listen(port, '127.0.0.1', () => console.log(`http://127.0.0.1:${port}${base}/`));
