// The scenes that this build of the site can show, from simulation/browser/generated/scenes.json (make generate). The office only
// when its splat was in simulation/browser/assets/ at build time (make sim-assets): it is not in git.
import index from '../../../../simulation/browser/generated/scenes.json';

export { index };
const SPLATS = import.meta.glob('../../../../simulation/browser/assets/*.spz', { query: '?url', import: 'default', eager: true });
export const splatUrl = (file) => Object.entries(SPLATS).find(([path]) => path.endsWith(`/${file}`))?.[1];
export const scenes = Object.fromEntries(Object.entries(index.scenes).filter(([, s]) => !s.splat || splatUrl(s.splat.file)));
