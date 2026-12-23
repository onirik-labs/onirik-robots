// The Markdown twin of each guide with steps, at the address of the page plus .md: start-here/motor-test.md. An assistant gets the words without the page around them.
import type { APIRoute } from 'astro';
import { GUIDES, whole } from '../../scripts/plain.ts';

export const getStaticPaths = () => GUIDES.map(({ name, page, path }) => ({ params: { guide: path.split('/').pop() }, props: { text: whole(name, page) } }));
export const GET: APIRoute = ({ props }) => new Response(props.text, { headers: { 'Content-Type': 'text/markdown; charset=utf-8' } });
