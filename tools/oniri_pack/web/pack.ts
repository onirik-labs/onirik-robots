// The page of a build pack: the 3D view of one robot, or of two behind a switch. The view itself is the one of the robot page.
import { createView, type Look, type View } from '../../../docs/src/scripts/robot-view.ts';
import { quantity, statusLabel } from '../../../docs/src/scripts/format.ts';

interface Spec { label: string; value: string | number | null; unit: string | null; status: string }
interface Part { id: string; name: string; system: string; solid: boolean; explode_mm: number[]; spec: Spec[] }
interface Robot {
  name: string;
  model: string; // a data: address, so that the page works as a file too
  parts: Part[];
  dimensions: (Spec & { id: string; from_mm: number[]; to_mm: number[] })[];
  systems: { id: string; name: string }[];
}
declare global {
  interface Window { ONIRI_PACK?: Robot[]; oniriPack?: { view: View | null; robot: number } }
}

const robots = window.ONIRI_PACK ?? [];
const section = document.querySelector<HTMLElement>('[data-explorer]');
if (section && robots.length) start(section);

function start(section: HTMLElement): void {
  const find = <T extends HTMLElement>(what: string) => section.querySelector<T>(what)!;
  const all = (what: string) => [...section.querySelectorAll<HTMLElement>(what)];
  const host = find('[data-view]'), labels = find('[data-labels]'), says = find('[data-says]'), facts = find('[data-part]');
  const state = { robot: robots.length - 1, part: null as string | null, dimensions: false, explode: 0 };
  let view: View | null = null, ticket = 0;
  window.oniriPack = { view, robot: state.robot };

  async function load(): Promise<void> {
    const mine = ++ticket, robot = robots[state.robot];
    view?.dispose();
    view = null;
    const label = (className: string) => Object.assign(document.createElement('span'), { className, hidden: true });
    const dimensions = robot.dimensions.map((d) => Object.assign(label('label dimension'), { textContent: quantity(d), title: d.label })), part = label('label');
    labels.replaceChildren(...dimensions, part);
    section.dataset.state = 'loading';
    try {
      const next = await createView({
        host, frame: find('[data-frame]'), label: `3D model: ${robot.name}`, describedBy: 'view-help', model: robot.model, parts: robot.parts,
        dimensions: robot.dimensions, dimensionLabels: dimensions, partLabel: part,
        nameOf: (id) => robot.parts.find((p) => p.id === id)!.name,
        onPick(id) { state.part = id; show(); },
        onLost: fail,
      });
      if (mine !== ticket) return next.dispose();
      view = next;
      section.dataset.state = 'ready';
    } catch (error) {
      console.warn(error);
      return fail();
    }
    window.oniriPack = { view, robot: state.robot };
    show();
  }

  function fail(): void {
    section.dataset.state = 'failed';
    says.textContent = 'The 3D view needs WebGL, and this browser does not give it. The pictures below show the same robot.';
  }

  function show(): void {
    const robot = robots[state.robot], part = robot.parts.find((p) => p.id === state.part);
    if (!part) state.part = null;
    view?.show({ parts: robot.parts.map((p) => p.id), selected: state.part, systems: [], explode: state.explode, dimensions: state.dimensions ? robot.dimensions.map((d) => d.id) : [] });
    for (const button of all('[data-robot]')) button.setAttribute('aria-pressed', String(Number(button.dataset.robot) === state.robot));
    find('[data-dimensions]').setAttribute('aria-pressed', String(state.dimensions));
    if (!part) return facts.replaceChildren('Tap a part to see its size and mass.');
    const list = document.createElement('dl');
    for (const field of part.spec) {
      const row = document.createElement('div'), name = document.createElement('dt'), value = document.createElement('dd'), status = document.createElement('small');
      name.textContent = field.label;
      status.textContent = field.value === null ? '' : ` ${statusLabel(field.status)}`;
      value.append(quantity(field), status);
      row.append(name, value);
      list.append(row);
    }
    facts.replaceChildren(Object.assign(document.createElement('h3'), { textContent: part.name }), list);
  }

  for (const button of all('[data-robot]')) button.addEventListener('click', () => {
    if (Number(button.dataset.robot) === state.robot) return;
    state.robot = Number(button.dataset.robot);
    void load();
  });
  for (const button of all('[data-look]')) button.addEventListener('click', () => view?.look(button.dataset.look as Look));
  for (const button of all('[data-zoom]')) button.addEventListener('click', () => view?.zoom(Number(button.dataset.zoom)));
  find('[data-dimensions]').addEventListener('click', () => { state.dimensions = !state.dimensions; show(); });
  find<HTMLInputElement>('[data-explode]').addEventListener('input', (event) => { state.explode = Number((event.target as HTMLInputElement).value) / 100; show(); });
  void load();
}
