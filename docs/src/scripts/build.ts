// What the pages about building the robot share. The data comes from tools/oniri_gen/drawings.py, see docs/src/data/build.json.
import build from '../data/build.json';
import parts from '../data/parts.json';
import { at } from './paths.ts';

export type StepId = keyof typeof build.steps;

const find = <T extends { id: string }>(list: T[], id: string): T => {
  const found = list.find((item) => item.id === id);
  if (!found) throw new Error(`the data has no ${id}`);
  return found;
};

export const drawing = (id: string) => find(build.drawings, id);
export const place = (id: string) => find(build.places, id);

/** A part by its name, and its place on the robot page. A part of a module needs the configuration that has it. */
export function part(id: string): { name: string; href: string } {
  const { name, module } = find(parts.parts, id);
  return { name, href: `${at('')}?${module ? `config=v0-${module}&` : ''}part=${id}` };
}

