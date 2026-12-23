// The shape of a tutorial step, as hardware/assembly/*.yaml writes it and tools/oniri_gen makes it into JSON. docs/dev/TUTORIALS.md has the rules.
export type Text = { text: string; from: string[]; code?: string; link?: string };
export type Wrong = { see: string; do: string; from: string[] };
/** gauge: the picture of a bolt at 1:1 in the set build (tools/oniri_gen/fastener_pictures.py), when its size has a length. */
/** group: a heading in the parts box of the inventory step (Parts, Bolts, Tools). */
export type Thing = { thing: string; count?: number; name: string; gauge?: string; group?: string };
/** The wire of a cable, from the cable table of wiring.yaml. */
export type Cable = { id: string; colour: string; size: string; wire: string; length: string; connector: string };
/** One end of a cable: its place, the terminal and what goes on the wire. */
export type End = { side: string; place: string; terminal: string; fit: string; picture: string };
export type Step = {
  id: string;
  at: string;
  /** The page that has the step, a name of LINKS. The wiring has one page, so its steps do not say it. */
  page?: string;
  title: string;
  who: string[];
  power?: boolean;
  again?: string[];
  need: Thing[];
  /** Where to buy small parts of the step. */
  buy?: { name: string; use: string; url: string }[];
  /** The picture row: one frame for each action. Without it the step has one picture, named like the step. */
  frames?: string[];
  /** The frames that show a sub-assembly on the bench, in a box of their own. */
  bench?: string[];
  do: string[];
  done: string;
  /** A check, or a line against mixing up two parts, that the step cannot do without. */
  /** The one danger or stop that the warning does not say. Always in sight. */
  careful?: string;
  notes?: string[];
  warn?: string[];
  /** A mistake breaks a part or hurts someone: right and wrong pictures, never folded away. */
  danger?: { right: string; wrong: string };
  /** The name of these two pictures, where it is not the id. */
  pair?: string;
  /** What nobody has measured or decided yet. It shows on the step, not in the fold-out. */
  open?: { name: string; value: string }[];
  measure?: { id: string; name: string; unit: string }[];
  ways?: { gui: string[]; odrivetool: string[] };
  code?: string;
  check?: string;
  wrong?: Wrong[];
  details: Text[];
  /** A wiring step connects one cable: its wire and a close-up of both ends. */
  cable?: Cable;
  ends?: End[];
  /** The face of the step in Spanish, from es.yaml. Nobody has checked it yet. */
  es?: { title: string; do: string[]; careful?: string; notes?: string[]; warn?: string[]; done: string; danger?: { right: string; wrong: string } };
};
export type Source = { name: string; url: string };
/** Trades that a step can name. "Two people" is a condition, not a trade. */
export const TRADES = ['Welder', 'Mechanic', 'Electrician', 'Software'];
/** Pages that a detail can point to, and the pages of the steps. at: the place of the page in the three parts of the build. */
export const LINKS: Record<string, { name: string; path: string; at?: string }> = {
  build: { at: '1', name: 'Build the chassis', path: 'start-here/build-v0/' },
  motor_test: { at: '2', name: 'Wheels on the table', path: 'start-here/motor-test/' },
  table_tests: { at: '3.1', name: 'Last tests on the table', path: 'start-here/table-tests/' },
  fit_parts: { at: '3.2', name: 'Fit the parts', path: 'start-here/fit-parts/' },
  wiring: { at: '3.3', name: 'Wire Onirik V0', path: 'start-here/wire-v0/' },
  fit_battery: { at: '3.4', name: 'Fit the battery', path: 'start-here/fit-battery/' },
  first_power: { at: '3.5', name: 'First power', path: 'start-here/first-power/' },
  build_notes: { name: 'Build notes', path: 'reference/build-notes/' },
  wiring_notes: { name: 'Wiring notes', path: 'reference/wiring-notes/' },
};
/** The address of a step, on the page that has it now. */
export const stepPath = (step: { at: string; page?: string }, page = step.page!) => `${LINKS[page]!.path}#step-${step.at}`;
/** What a person reads on the step itself: the lines to do, the warning and the check. */
export const words = (step: Step) => [...step.do, ...(step.warn ?? []), step.done].join(' ');
