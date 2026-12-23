// Serves each tutorial as plain Markdown at tutorials/<name>.md, and each of its steps at tutorials/<name>-<step>.md. See scripts/plain.ts.
import type { APIRoute } from 'astro';
import { step, TUTORIALS, whole } from '../../scripts/plain.ts';

export const getStaticPaths = () => Object.entries(TUTORIALS).flatMap(([name, { name: title, data }]) => [
  { params: { file: `${name}.md` }, props: { text: whole(name) } },
  // steps with one number share a file
  // a wiring step also keeps the file of its number from before W0 to W17 (owner, 2026-12-17): wiring-4.md is W4
  ...[...new Set(data.steps.map((s) => s.at))].flatMap((at) => [at, ...(at.startsWith('W') ? [at.slice(1)] : [])].map((file) => ({ params: { file: `${name}-${file}.md` }, props: { text: [`# ${title}, revision ${data.revision}`, ...data.steps.filter((s) => s.at === at).map((s) => step(name, s))].join('\n\n') } }))),
]);
export const GET: APIRoute = ({ props }) => new Response(props.text, { headers: { 'Content-Type': 'text/markdown; charset=utf-8' } });
