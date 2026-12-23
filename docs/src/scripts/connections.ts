// Every wire with both of its ends, as tools/oniri_gen/connections.py makes it from hardware/assembly/connections.yaml: the pictures of a step, its plain text
// and the checklist all read it here.
import data from '../data/connections.json';
import type { Step } from '../components/tutorial/types.ts';

/** One end of a wire: one row of the checklist. fit: what is on the end. */
export type Row = { id: string; side: string; part: string; terminal: string; fit: string };
export type Wire = { id: string; picture: string; colour: string; length?: string; size: string; rows: Row[]; cable?: string; steps?: string[]; who?: string; note?: string; open?: string };
/** One step of a checklist of the table: what to check before, the wires by id, what to write down, and what must be true after. */
export type Stage = { id: string; at: string; title: string; before: string[]; warn: string[]; wires: string[]; fields: { id: string; name: string; unit: string }[]; after: string[] };
type Free = { part: string; terminals: string[]; why: string }[];

export const TABLE = data.table as Wire[], ROBOT = data.robot as Wire[];
export const LISTS = data.checklists as Record<'wheels' | 'table_tests', Stage[]>;
export const FREE = { table: data.table_free as Free, robot: data.robot_free as Free };

/** The wires that a step connects: the motor test names its steps, a step of the wiring has its cable. */
export function wiresOf(set: string, step: Step): Wire[] {
  if (set === 'motor-test') return TABLE.filter((wire) => wire.steps!.includes(step.id));
  return set === 'wiring' && step.cable ? ROBOT.filter((wire) => wire.cable === step.cable!.id) : [];
}

/** One wire as a line of text. */
export const line = ({ id, rows, colour, length, size, note, open }: Wire) =>
  `${id}: ${['From', 'To'].map((side) => `${side.toLowerCase()} ${rows.filter((row) => row.side === side).map((row) => `${row.part}, ${row.terminal} (${row.fit})`).join(' and ')}`).join(' ')}. Wire: ${colour}${length ? `, ${length}` : ''}, ${size}.${note ? ` ${note}.` : ''}${open ? ` ${open}.` : ''}`;
