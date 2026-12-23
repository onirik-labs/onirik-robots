// What the page with the drawings shows about a part and a sheet. It puts together what build.json, wiring.json and parts.json know, and adds no facts.
import build from '../data/build.json' with { type: 'json' };
import parts from '../data/parts.json' with { type: 'json' };
import wiring from '../data/wiring.json' with { type: 'json' };

export interface Sheet {
  id: string;
  title: string;
  wait: boolean;
  files: Record<string, string>;
  /** Parts that it is about, and all that it shows. */
  parts: string[];
  shows: string[];
}
/** A text in English and in Spanish. */
export interface Both { en: string; es: string }
export interface Card {
  id: string;
  name: string;
  size: Both | null;
  /** Words of robot.json for where the size comes from. Empty for the small parts, which have none. */
  sources: string[];
  facts: { label: Both; value: Both }[];
  wait: boolean;
  files: [kind: string, file: string][];
  /** Its own sheet, or the one that shows it best. */
  sheet: string | null;
  /** Equal parts. A sheet often shows only one of them. */
  like: string[];
  /** The 3D view has it. */
  solid: boolean;
  module: string | null;
}

const spanish: Record<string, string> = { ...build.es, ...Object.fromEntries(wiring.drawings.map((d) => [d.title, d.title_es])) };
export function inSpanish(text: string): string {
  if (!Object.hasOwn(spanish, text)) throw new Error(`hardware/assembly/es.yaml has no ${JSON.stringify(text)}`);
  return spanish[text];
}
export const both = (en: string): Both => ({ en, es: inSpanish(en) });

const english = (value: number) => value.toLocaleString('en');
/** A number in Spain: a comma for the decimals, and nothing between the thousands. */
const comma = (value: number) => String(value).replace('.', ',');
const measured = (say: (n: (value: number) => string) => string): Both => ({ en: say(english), es: say(comma) });
const times = (size: number[]) => measured((n) => `${size.map(n).join(' × ')} mm`);

export const sheets: Sheet[] = [...build.drawings, ...wiring.drawings.map((d) => ({ ...d, wait: false, parts: [] }))];
export const welder = build.welder.files;

const SIZES = ['Length', 'Width', 'Height', 'Diameter'];

/** The drawing that is only about this part, or else one that shows it. A diagram of the wiring is no drawing of a part. */
function sheetOf(id: string, like: string[]): string | null {
  const own = build.drawings.filter((d) => d.parts.includes(id) || d.id === id).sort((a, b) => a.parts.length - b.parts.length);
  return (own[0] ?? build.drawings.find((d) => d.shows.some((shown) => shown === id || like.includes(shown))))?.id ?? null;
}

function cardOf(id: string): Card {
  const part = parts.parts.find((p) => p.id === id), place = build.places.find((p) => p.id === id);
  const sheet = build.drawings.find((d) => d.size_mm && (d.parts.includes(id) || d.id === id)), tube = build.cut_list.rows.find((r) => r.parts.includes(id));
  const like = (sheet?.parts ?? tube?.parts ?? []).filter((other) => other !== id);
  const of = sheetOf(id, like), about = build.drawings.find((d) => d.id === of);
  const shape = part?.shape as { size_mm?: number[]; diameter_mm?: number; length_mm?: number } | null | undefined;
  const facts: Card['facts'] = [];
  let size: Both | null = null;
  if (tube) {
    size = times([tube.length_mm]);
    facts.push({ label: both('Tube'), value: { en: `${build.cut_list.section_mm} mm`, es: `${build.cut_list.section_mm} mm` } });
  } else if (sheet) size = times(sheet.size_mm!);
  else if (shape?.diameter_mm) size = measured((n) => `Ø ${n(shape.diameter_mm!)} × ${n(shape.length_mm!)} mm`);
  else if (shape?.size_mm) size = times(shape.size_mm);
  else if (place) size = times(place.size_mm.filter(Boolean));
  const material = tube ? build.cut_list.material : about?.parts.includes(id) || about?.id === id ? about.material : null;
  if (material) facts.push({ label: both('Material'), value: both(material) });
  const quantity = tube?.quantity ?? sheet?.quantity;
  if (quantity) facts.push({ label: both('Quantity'), value: { en: String(quantity), es: String(quantity) } });
  const files = Object.entries(part?.files ?? {}).map(([kind, file]): [string, string] => [kind.toUpperCase(), file]);
  if (sheet?.files.dxf) files.push(['DXF', sheet.files.dxf]);
  return {
    id, name: part?.name ?? place?.name ?? sheet!.title, size, facts, files, like, sheet: of, wait: !!sheet?.wait, solid: !!part?.solid, module: part?.module ?? null,
    sources: part ? [...new Set(part.spec.filter((row) => SIZES.includes(row.label)).map((row) => row.status))] : [],
  };
}

/** Every part of the robot, and what only the drawings have. */
export const cards: Card[] = [...new Set([...parts.parts.map((p) => p.id), ...sheets.flatMap((s) => s.shows)])].map(cardOf);
export const card = (id: string): Card => cards.find((c) => c.id === id)!;
