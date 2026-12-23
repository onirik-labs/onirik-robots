// Each tutorial as plain Markdown, for a person or an assistant that reads text: the whole tutorial, and each step at its own address.
// The words are those of the page, from the same JSON; nothing here is written twice. docs/dev/TUTORIALS.md: "Plain text version".
import build from '../data/build-tutorial.json';
import motor from '../data/motor-test.json';
import wiring from '../data/wiring-tutorial.json';
import { line, wiresOf } from './connections.ts';
import { LINKS, stepPath, type Source, type Step } from '../components/tutorial/types.ts';

const SITE = 'https://oniriklabs.ai/robot/';
type Data = { meter?: string[]; revision: string; sources: Record<string, Source>; steps: Step[]; code?: Record<string, string> };
/** File name to its tutorial: its title and its data. A file has all steps of one source, also when they are on more than one page: each step says its page. */
export const TUTORIALS: Record<string, { name: string; data: Data }> = {
  'motor-test': { name: 'Test the motor drivers on the table', data: motor as unknown as Data },
  build: { name: 'Build Onirik V0', data: build as unknown as Data },
  wiring: { name: 'Wire Onirik V0', data: wiring as unknown as Data },
};
const pageOf = (s: Step) => s.page ?? 'wiring';
const label = (page: string) => `${LINKS[page]!.at} ${LINKS[page]!.name}`;

const list = (items: string[]) => items.map((item) => `- ${item}`).join('\n');

export function step(name: string, s: Step): string {
  const { data } = TUTORIALS[name]!;
  const read = (keys: string[]) => keys.map((key) => data.sources[key]).filter(Boolean).map((source) => `${source!.name} <${source!.url}>`).join('; ');
  const parts: string[] = [
    `## Step ${s.at}: ${s.title}`,
    `Who: ${s.who.join(', ')}. On the page "${label(pageOf(s))}": ${SITE}${stepPath(s, pageOf(s))}`,
  ];
  if (s.warn) parts.push(s.warn.map((text) => `**Warning:** ${text}`).join('\n'));
  if (s.careful) parts.push(`**Careful:** ${s.careful}`);
  if (s.open) parts.push(`Not measured or not decided yet:\n${list(s.open.map(({ name, value }) => `${name}: ${value}`))}`);
  parts.push(`You need:\n${list(s.need.map((thing) => `${thing.count ? `${thing.count}x ` : ''}${thing.name}`))}`);
  if (s.buy) parts.push(`To buy:\n${list(s.buy.map(({ name, use, url }) => `${name}. ${use} ${url}`))}`);
  if (s.notes) parts.push(s.notes.join('\n'));
  if (s.do.length) parts.push(`Do this:\n${s.do.map((text, i) => `${i + 1}. ${text}`).join('\n')}`);
  if (s.code && data.code?.[s.code]) parts.push('```\n' + data.code[s.code] + '\n```');
  if (s.danger) parts.push(`Right: ${s.danger.right}. Never: ${s.danger.wrong}.`);
  if (s.cable && s.ends) parts.push(`Cable ${s.cable.id}: ${s.cable.wire}, ${s.cable.length}.\n${list(s.ends.map((end) => `${end.side} ${end.place}: ${end.terminal}. ${end.fit}`))}`);
  const wires = wiresOf(name, s);
  if (wires.length) parts.push(`Each wire, both ends:\n${list(wires.map(line))}`);
  parts.push(`**${name === 'motor-test' ? 'Go on only if' : 'Done when'}**${s.danger ? ' (two people check)' : ''}: ${s.done}`);
  const see = (key?: string) => (key && LINKS[key] ? ` See ${LINKS[key].name}: ${SITE}${LINKS[key].path}` : '');
  parts.push(`Why and sources:\n${list(s.details.map((d) => `${d.text}${d.from.length ? ` (${read(d.from)})` : ''}${see(d.link)}`))}`);
  return parts.join('\n\n') + '\n';
}

/** The steps of one page, for its Markdown twin at the address of the page plus .md. */
export const GUIDES = Object.entries(TUTORIALS).flatMap(([name, { data }]) => [...new Set(data.steps.map(pageOf))].map((page) => ({ name, page, path: LINKS[page]!.path.replace(/\/$/, '') })));

export function whole(name: string, page?: string): string {
  const tutorial = TUTORIALS[name]!;
  const title = page ? label(page) : tutorial.name;
  const data = page ? { ...tutorial.data, steps: tutorial.data.steps.filter((s) => pageOf(s) === page) } : tutorial.data;
  const pages = [...new Set(data.steps.map(pageOf))];
  return [
    `# ${title}`,
    `Revision ${data.revision}. A draft, and it can still have mistakes. The three parts of the build and their order: ${SITE}start-here/build-robot/`,
    `The pages with pictures:\n${list(pages.map((page) => `${label(page)}, steps ${data.steps.find((s) => pageOf(s) === page)!.at} to ${data.steps.findLast((s) => pageOf(s) === page)!.at}: ${SITE}${LINKS[page]!.path}`))}`,
    'If you are not sure, stop and ask. Never guess a polarity.',
    ...(data.meter ? [`## How to use the meter\n\n${list(data.meter)}`] : []),
    ...data.steps.map((s) => step(name, s)),
  ].join('\n\n');
}
