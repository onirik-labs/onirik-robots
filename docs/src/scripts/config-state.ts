// The chosen configuration and part, as they stand in the URL: ?config=<id>&part=<id>.
// Nothing here touches the page, so the unit tests run in plain Node. site.ts makes the one store that the pages share.
// The rules for a configuration id are those of tools/oniri_gen/config.py.

export interface Module {
  id: string;
  name: string;
  selectable: boolean;
  reason: string;
}
export interface Config {
  id: string;
  name: string;
  modules: string[];
  parts: string[];
}
/** The parts of configs.json that count here. */
export interface Configs {
  default: string;
  aliases: Record<string, string>;
  modules: Module[];
  configs: Config[];
}
/** The parts of parts.json that count here. */
export interface Parts {
  parts: { id: string; name: string }[];
}

export type Reason = 'unknown-config' | 'concept-module' | 'unknown-part' | 'part-not-in-config';
/** Something in a link that was not followed. `text` is ready to show. */
export interface Notice {
  reason: Reason;
  requested: string;
  text: string;
}
export interface State {
  config: string;
  part: string | null;
  notices: Notice[];
}

export interface Catalog {
  configs: Configs;
  parts: Parts;
}

export function configById(catalog: Catalog, id: string): Config {
  const found = catalog.configs.configs.find((c) => c.id === id);
  if (!found) throw new Error(`no configuration ${id}`);
  return found;
}

/** The id of the configuration with exactly these modules, in any order; null if it cannot be chosen. */
export function configWith(catalog: Catalog, modules: string[]): string | null {
  const wanted = [...modules].sort().join('-');
  return catalog.configs.configs.find((c) => [...c.modules].sort().join('-') === wanted)?.id ?? null;
}

/** The id after switching one module on or off; null if that configuration cannot be chosen. */
export function toggleModule(catalog: Catalog, config: string, module: string): string | null {
  const now = configById(catalog, config).modules;
  return configWith(catalog, now.includes(module) ? now.filter((m) => m !== module) : [...now, module]);
}

/** Reads ?config= and ?part=. What is missing gets the default; what is wrong gets the default and a notice. */
export function parse(search: string, catalog: Catalog): State {
  const query = new URLSearchParams(search);
  const { id, notice } = resolveConfig(query.get('config'), catalog);
  const notices = notice ? [notice] : [];
  const part = query.get('part') || null;
  const wrong = part && wrongPart(part, id, catalog);
  if (wrong) notices.push(wrong);
  return { config: id, part: wrong ? null : part, notices };
}

/** The same query with this configuration and part; other parameters stay. */
export function format(state: { config: string; part?: string | null }, search = ''): string {
  const query = new URLSearchParams(search);
  query.set('config', state.config);
  if (state.part) query.set('part', state.part);
  else query.delete('part');
  return `?${query}`;
}

function resolveConfig(requested: string | null, { configs }: Catalog): { id: string; notice?: Notice } {
  if (!requested) return { id: configs.default };
  const known = (id: string) => configs.configs.some((c) => c.id === id);
  if (known(requested)) return { id: requested };
  if (Object.hasOwn(configs.aliases, requested)) return { id: configs.aliases[requested] };
  const [version, ...modules] = requested.split('-');
  const sorted = [version, ...modules.sort()].join('-');
  if (known(sorted)) return { id: sorted };
  const name = configs.configs.find((c) => c.id === configs.default)!.name;
  const concept = version === configs.default && configs.modules.find((m) => !m.selectable && modules.includes(m.id));
  const notice: Notice = concept
    ? { reason: 'concept-module', requested, text: `${concept.name} cannot be selected. ${concept.reason} You see ${name}.` }
    : { reason: 'unknown-config', requested, text: `The link asks for a configuration that does not exist. You see ${name}.` };
  return { id: configs.default, notice };
}

function wrongPart(requested: string, config: string, catalog: Catalog): Notice | null {
  const part = catalog.parts.parts.find((p) => p.id === requested);
  if (!part) return { reason: 'unknown-part', requested, text: 'The link asks for a part that does not exist.' };
  const { name, parts } = configById(catalog, config);
  if (parts.includes(requested)) return null;
  return { reason: 'part-not-in-config', requested, text: `${part.name} is not part of ${name}.` };
}

/** What the store needs from `window`. */
export interface Browser {
  location: { search: string; hash: string };
  history: { state: unknown; replaceState(data: unknown, unused: string, url: string): void };
  addEventListener(type: 'popstate', listener: () => void): void;
}

export interface Store {
  readonly catalog: Catalog;
  get(): State;
  /** Changes the configuration, the part, or both. A part that the new configuration does not have is let go.
   *  An id that cannot be chosen changes nothing and throws: only a link can hold one, and links go through parse(). */
  set(change: { config?: string; part?: string | null }): void;
  /** Calls the listener now and after every change. Returns a function that stops it. */
  subscribe(listener: (state: State) => void): () => void;
}

/** Keeps the URL and the state equal. It replaces the history entry, so Back leaves the page instead of undoing each click. */
export function createStore(catalog: Catalog, browser: Browser): Store {
  let state = parse(browser.location.search, catalog);
  const listeners = new Set<(state: State) => void>();

  const write = () => {
    const search = format(state, browser.location.search);
    if (search !== browser.location.search) browser.history.replaceState(browser.history.state, '', search + browser.location.hash);
  };
  const update = (next: State) => {
    state = next;
    write();
    for (const listener of [...listeners]) listener(state);
  };

  // A page without a query keeps its short address until something is chosen
  if (new URLSearchParams(browser.location.search).has('config') || state.notices.length) write();
  // Back and forward between entries of this page. A jump to #main also comes here: it changes nothing, so a notice stays.
  browser.addEventListener('popstate', () => {
    const next = parse(browser.location.search, catalog);
    if (next.config !== state.config || next.part !== state.part || next.notices.length) update(next);
  });

  return {
    catalog,
    get: () => state,
    set(change) {
      const config = change.config ?? state.config;
      const { parts } = configById(catalog, config);
      let part = change.part === undefined ? state.part : change.part;
      if (part && !parts.includes(part)) {
        if (change.part) throw new Error(`no part ${part} in ${config}`);
        part = null;
      }
      if (config !== state.config || part !== state.part || state.notices.length) update({ config, part, notices: [] });
    },
    subscribe(listener) {
      listeners.add(listener);
      listener(state);
      return () => void listeners.delete(listener);
    },
  };
}
