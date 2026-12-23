// Serves the workshop drawings of hardware/generated/drawings at files/drawings/<name>, so that the repository has them only once.
import type { APIRoute } from 'astro';

const texts = import.meta.glob<string>('../../../../../hardware/generated/drawings/*', { query: '?raw', import: 'default', eager: true });

export const getStaticPaths = () => Object.entries(texts).map(([path, text]) => ({ params: { file: path.slice(path.lastIndexOf('/') + 1) }, props: { text } }));
export const GET: APIRoute = ({ props }) => new Response(props.text);
