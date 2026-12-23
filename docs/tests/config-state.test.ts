// make test-docs. What is tested is how a link is read. The robot has no module that can be selected yet, so the catalog here has two examples beside the real mast.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { type Browser, type Catalog, configWith, createStore, format, parse, toggleModule } from '../src/scripts/config-state.ts';

const read = (name: string) => JSON.parse(readFileSync(new URL(`../src/data/${name}.json`, import.meta.url), 'utf8'));
const real: Catalog = { configs: read('configs'), parts: read('parts') };
const base = real.configs.configs[0], mast = real.configs.modules.find((m) => m.id === 'mast')!;
const example = (id: string, modules: string[], parts: string[]) => ({ id, name: id, modules, parts: [...base.parts, ...parts] });
const catalog: Catalog = {
  configs: {
    default: 'v0',
    aliases: { 'v0-tray-lid': 'v0-lid-tray' },
    modules: [{ id: 'lid', name: 'Example lid', selectable: true, reason: '' }, { id: 'tray', name: 'Example tray', selectable: true, reason: '' }, mast],
    configs: [base, example('v0-lid', ['lid'], ['lid_plate']), example('v0-tray', ['tray'], ['tray_panel']), example('v0-lid-tray', ['lid', 'tray'], ['lid_plate', 'tray_panel'])],
  },
  parts: { parts: [...real.parts.parts, { id: 'lid_plate', name: 'Example lid' }, { id: 'tray_panel', name: 'Example tray' }] },
};
const reasons = (search: string) => parse(search, catalog).notices.map((n) => n.reason);

test('a link without a query, or with empty values, gives the default without a notice', () => {
  for (const search of ['', '?', '?config=', '?config=&part=', '?other=1']) {
    assert.deepEqual(parse(search, catalog), { config: 'v0', part: null, notices: [] });
  }
});

test('every configuration and every part of it can be linked', () => {
  for (const { id, parts } of catalog.configs.configs) {
    for (const part of parts) assert.deepEqual(parse(format({ config: id, part }), catalog), { config: id, part, notices: [] });
  }
});

test('modules may come in any order', () => {
  assert.deepEqual(parse('?config=v0-tray-lid', catalog), { config: 'v0-lid-tray', part: null, notices: [] });
  const without = { ...catalog, configs: { ...catalog.configs, aliases: {} } };
  assert.equal(parse('?config=v0-tray-lid', without).config, 'v0-lid-tray');
  const renamed = { ...catalog, configs: { ...catalog.configs, aliases: { old: 'v0-lid' } } };
  assert.equal(parse('?config=old', renamed).config, 'v0-lid');
});

test('an unknown configuration gives the default and says so', () => {
  for (const id of ['v9', 'v9-lid', 'v9-mast', 'lid', 'v0-', 'v0-arm', 'v0-lid-lid', 'V0', 'constructor', '__proto__', '<b>']) {
    const state = parse(`?${new URLSearchParams({ config: id })}`, catalog);
    assert.equal(state.config, 'v0');
    assert.deepEqual(state.notices.map((n) => [n.reason, n.requested]), [['unknown-config', id]]);
  }
});

test('v0 is the only configuration now, and old links to modules that are gone give it with a notice', () => {
  assert.deepEqual([real.configs.configs.map((c) => c.id), real.configs.modules.map((m) => m.id)], [['v0'], ['mast']]);
  for (const id of ['v0-deck', 'v0-cover', 'v0-cover-deck', 'v0-deck-cover']) {
    const { config, part, notices } = parse(`?config=${id}&part=battery`, real);
    assert.deepEqual([config, part, notices.map((n) => n.reason)], ['v0', 'battery', ['unknown-config']]);
  }
  assert.deepEqual(parse('?config=v0-deck&part=deck_plate', real).notices.map((n) => n.reason), ['unknown-config', 'unknown-part']);
});

test('a concept module is rejected with the reason from the data', () => {
  for (const id of ['v0-mast', 'v0-mast-lid', 'v0-lid-mast']) {
    const { config, notices: [notice] } = parse(`?config=${id}`, catalog);
    assert.deepEqual([config, notice.reason], ['v0', 'concept-module']);
    assert.ok(notice.text.includes(mast.reason));
  }
});

test('a part that is unknown, or not in this configuration, is dropped with a notice', () => {
  assert.deepEqual(reasons('?part=door'), ['unknown-part']);
  assert.deepEqual(reasons('?config=v0&part=lid_plate'), ['part-not-in-config']);
  assert.deepEqual(reasons('?config=v9&part=door'), ['unknown-config', 'unknown-part']);
  assert.equal(parse('?config=v0-lid&part=lid_plate', catalog).part, 'lid_plate');
});

test('format keeps other parameters and leaves out an empty part', () => {
  assert.equal(format({ config: 'v0', part: 'wheel_left' }), '?config=v0&part=wheel_left');
  assert.equal(format({ config: 'v0-lid', part: null }, '?config=v0&part=camera&view=top'), '?config=v0-lid&view=top');
});

test('modules switch on and off, in any order, and a concept never does', () => {
  assert.equal(toggleModule(catalog, 'v0', 'lid'), 'v0-lid');
  assert.equal(toggleModule(catalog, 'v0-lid', 'tray'), 'v0-lid-tray');
  assert.equal(toggleModule(catalog, 'v0-lid-tray', 'tray'), 'v0-lid');
  assert.equal(toggleModule(catalog, 'v0', 'mast'), null);
  assert.equal(configWith(catalog, ['lid', 'tray']), 'v0-lid-tray');
  assert.equal(configWith(catalog, ['lid', 'lid']), null);
});

/** A window with an address bar and a Back button, and nothing else. */
function fakeBrowser(url: string) {
  let pop = () => {};
  const place = (to: string) => { const { search, hash } = new URL(to, 'http://x'); Object.assign(browser.location, { search, hash }); };
  const browser = {
    location: { search: '', hash: '' },
    written: [] as string[],
    history: { state: { kept: true }, replaceState(state: unknown, _: string, to: string) { assert.deepEqual(state, { kept: true }); browser.written.push(to); place(to); } },
    addEventListener: (_: 'popstate', listener: () => void) => { pop = listener; },
    go(to: string) { place(to); pop(); },
  } satisfies Browser & Record<string, unknown>;
  place(url);
  return browser;
}

test('the store writes a choice to the URL and tells its listeners', () => {
  const browser = fakeBrowser('/robot/#main');
  const store = createStore(catalog, browser);
  assert.deepEqual(browser.written, []); // a short address stays short
  const seen: string[] = [];
  const stop = store.subscribe((s) => seen.push(`${s.config} ${s.part}`));
  store.set({ config: 'v0-lid', part: 'lid_plate' });
  store.set({ config: 'v0-lid' }); // no change, no call
  store.set({ config: 'v0' }); // the lid goes, and its part with it
  stop();
  store.set({ part: 'camera' });
  assert.deepEqual(seen, ['v0 null', 'v0-lid lid_plate', 'v0 null']);
  assert.deepEqual(browser.written, ['?config=v0-lid&part=lid_plate#main', '?config=v0#main', '?config=v0&part=camera#main']);
});

test('the store corrects a wrong link and keeps the notice until the next choice', () => {
  const browser = fakeBrowser('/robot/?config=v0-mast');
  const store = createStore(catalog, browser);
  assert.deepEqual(browser.written, ['?config=v0']);
  browser.go('?config=v0#main'); // the skip link
  assert.equal(store.get().notices.length, 1);
  store.set({ config: 'v0' });
  assert.equal(store.get().notices.length, 0);
});

test('back and forward bring the state of the address back', () => {
  const browser = fakeBrowser('/robot/?config=v0-lid');
  const store = createStore(catalog, browser);
  const seen: string[] = [];
  store.subscribe((s) => seen.push(s.config));
  browser.go('?config=v0-tray');
  browser.go('?config=v0-lid');
  assert.deepEqual(seen, ['v0-lid', 'v0-tray', 'v0-lid']);
});

test('the store refuses an id that cannot be chosen, and stays as it is', () => {
  const store = createStore(catalog, fakeBrowser('/robot/'));
  assert.throws(() => store.set({ config: 'v0-mast' }), /no configuration v0-mast/);
  assert.throws(() => store.set({ part: 'lid_plate' }), /no part lid_plate in v0/);
  assert.deepEqual(store.get(), { config: 'v0', part: null, notices: [] });
});
