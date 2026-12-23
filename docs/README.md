# Onirik V0 docs

Built with [Starlight](https://starlight.astro.build) (Astro). Structure follows [Diátaxis](https://diataxis.fr): tutorials (Start here), how-to guides, reference and explanation.

- `npm ci` then `npm run dev` to preview, `npm run build` to build. `make docs` in the root of the repository also adds the Rust API reference, in `/robot/api/`. The site lives under `/robot`, so links in pages are relative.
- Numbers are never copied by hand. `make generate` writes them from `../hardware`, and the pages read:

| File | What it holds |
|---|---|
| `src/data/robot.json` | Identity, specs (value, unit, status), dimension lines to draw over the model, what each status means |
| `src/data/parts.json` | Every part of every module: system, shape, spec, BOM rows, STEP file, explode vector |
| `src/data/configs.json` | Configurations with their parts, mass, size, cost and files; the modules and why each can or cannot be selected; aliases |
| `src/data/bom.json` | BOM rows with the parts they belong to; `not_on_model` lists the rows the 3D model does not show |
| `src/data/build.json` | The build guide: drawings with their files and the parts on them, their words in Spanish, cut list, what to measure first, places on the floor plate, and the words of each step from `../hardware/assembly/build.yaml` |
| `src/data/wiring.json` | The cables, the stop circuit, the settings of the motor drivers and the first power test, from `../hardware/assembly/wiring.yaml` |
| `src/data/connections.json`, `src/data/connections/*.svg` | Every wire of the motor test and of the robot with both of its ends, from `../hardware/assembly/connections.yaml`: a picture for each wire, a row of the checklist for each end. `checklists` has the steps of the two lists to print, one for each guide of the table |
| `src/data/motor-test.json`, `src/data/motor-test/*.svg` | The tests on the table, from `../hardware/assembly/motor-test.yaml`: steps with their page, sources, fields of the GUI, commands, and a picture for each step and thing |
| `public/site.json` | A summary for other sites, with link templates. Adding a field is free; removing or renaming one raises `schema` |
| `public/poster.svg` | Line drawing of the base robot in `currentColor` |
| `public/files/` | Copies of the CAD files to download |

The workshop drawings have no copy here: `src/pages/files/drawings/[file].ts` serves them from `../hardware/generated/drawings`, at `files/drawings/`.

`public/favicon.svg`, `public/_headers` and `public/third-party-notices.txt` are made by hand.

Paths in these files are relative to the root of the site. Lengths are millimetres. A value that is not known yet is `null` with status `TBD`.

## The test of the motor drivers

`start-here/build-robot.mdx` is the start page of the build. Its three parts are in the menu: parts 1 and 2 as links, part 3 as a group. `pages` in `build.yaml` and `motor-test.yaml` says with which step a page begins, so a step
is written once and keeps its number. A step that moved to another page has a forward on the old one (`moved` in `components/tutorial/Tutorial.astro`). The forwards show only to an old link without JavaScript, and `llms.txt` leaves them out.

A guide shows one step at a time: `components/motor-test/MotorTest.astro` has all steps of its page in the HTML, so it also works without JavaScript and on paper, one page for each step.
The steps of the table have no boxes: what a person ticks and writes down is in `components/build/TableList.astro`, on `first-wheel.mdx` and `table-tests-checklist.mdx`.
`npx playwright test motor-test table-list parts` goes through all of it; with `SHOTS=<folder>` it also saves the pictures and the PDFs.

## Pages that are not documentation

`src/pages/` holds the robot page (`index.astro`) and the page with the drawings (`drawings.astro`). `simulate.astro` is the browser simulation on a page of its own, and `start-here/try-in-browser` has it in the docs. `cad.astro` sends old links on to the drawings. The simulation itself is `components/BrowserSimulation.astro` with `scripts/sim/`; its scenes come from `../simulation/browser/generated` (`make gen-browser`). They share:

| File | What it gives |
|---|---|
| `src/components/SiteBar.astro` | The bar with the wordmark and the menu, also on the documentation pages. The landing page has a copy in its own repository: change both |
| `src/components/RobotNav.astro` | The line below the bar on the robot page and the page with the drawings, with a link to each |
| `src/layouts/Experience.astro` | Head, skip link, bar, footer. Props: `title`, `description`, `current` (`robot`, `drawings` or `simulate`), `wide` for a page with a large viewer. Slots: the content, and `head` |
| `src/styles/experience.css` | Base styles and the building blocks of `dev/DESIGN.md`: `.eyebrow`, `.lead`, `.cards` with `.card`, `.button` (`.primary`), `.scroll` around a wide table, `.visually-hidden` |
| `src/components/StatusPill.astro` | `<StatusPill status="estimate" />` shows a status of `robot.json` with its explanation. `<StatusPill tone="soon" text={reason}>planned</StatusPill>` shows your own words; tones are `ok`, `soon` and `quiet` |
| `src/components/Notice.astro` | A short message. From a script, clone it from a `<template>` into an element with `role="status"` |
| `src/scripts/format.ts` | `price()`, `cost()`, `mass()`, `quantity()`, `statusLabel()`. They write an unknown value as "Not known yet" |
| `src/scripts/paths.ts` | `at('drawings/')` is the address of a page or of a file named in the data |
| `src/scripts/site.ts` | `store`: the chosen configuration and part, shared by every script of a page |

The robot page adds `RobotExplorer.astro` (the 3D view and its controls), `Configurator.astro` (modules and totals) and `PartDetails.astro`
(everything about one part). The last one is in the HTML once for every part; the panel beside the 3D view shows a copy. In `src/scripts/`:

| File | What it does |
|---|---|
| `explorer.ts` | Connects the page and `store` to the 3D view, and shows the drawing with a message when there is no 3D view |
| `robot-view.ts` | The 3D view: model, light, camera, shadows, labels. Only this file and `ground-shadow.ts` use three.js, and they load after the page |
| `label-places.ts` | Where the labels of the dimension lines go, so that all of them can be read. No page and no three.js in it |
| `gestures.ts`, `framing.ts`, `dimension-lines.ts`, `eased.ts` | What a pointer or key means, where the camera stands, where dimension lines go, how things glide |

For tests, the element `[data-explorer]` has `data-state` (`poster`, `loading`, `ready` or `failed`) and a read-only `robotView`: `visibleParts`, `selected`,
`moving`, `frames`, `extent` (the space the robot takes on the page, with its dimension lines) and `pointOf(part)`, a point on the page where a click hits that part.

`.frame` in `RobotExplorer.astro` is the space that the robot, its dimension lines and their labels may fill. Keep the title, the buttons and the controls outside it.

**The configuration is in the URL**: `?config=<id>&part=<id>`. `src/scripts/config-state.ts` reads and writes it, without touching the page.

```ts
import { configById, toggleModule } from '../scripts/config-state.ts';
import { store } from '../scripts/site.ts';

store.subscribe(({ config, part, notices }) => { /* called now and after every change */ });
store.set({ part: 'wheel_left' });                       // part: null selects nothing
const next = toggleModule(store.catalog, store.get().config, 'arm'); // null if that cannot be chosen
if (next) store.set({ config: next });                   // a part that is not in it is let go
configById(store.catalog, store.get().config).parts;     // ids of the parts to show
```

- `store.set()` replaces the history entry, so Back leaves the page. It throws on an id that cannot be chosen.
- A link with something wrong in it gives the default and a notice with a `reason`: `unknown-config`, `concept-module`, `unknown-part` or
  `part-not-in-config`. The layout shows the notices at the top of the page, so a page does not have to.
- A part can be one that the 3D model does not show (`solid: false` in `parts.json`), such as the wiring.
- `<a href={at('drawings/')} data-carry="config part">` takes the configuration and the part along; `data-carry="config"` only the first. `lang` adds the language of the drawings.
  A link that a script adds later gets them at the next change. The documentation pages do not keep the configuration.
- Without JavaScript the pages show the default. Put what matters in the HTML.

## The page with the drawings

`src/pages/drawings.astro` has every sheet and file as a plain link, so it works without JavaScript. `scripts/drawings.ts` turns the list into a window:

| File | What it does |
|---|---|
| `components/drawings/Viewer.astro` | The list of sheets, the window, and the panel with the parts. `Card.astro` is one part, `Files.astro` the files of a sheet, `Wait.astro` the words "Do not cut yet" |
| `components/drawings/T.astro` | `<T en="Files" />` writes a text in both languages; `data-lang` on `<html>` shows one. `../tools/oniri_gen/words.py` reads these texts from the source, so write them out between the quotes |
| `scripts/drawing-data.ts` | Puts together what `build.json`, `wiring.json` and `parts.json` say about a part |
| `scripts/drawings.ts` | Sheet, language and part, and the URL: `?sheet=<id>&lang=es&config=<id>&part=<id>` |
| `scripts/drawing-view.ts`, `scripts/pan-zoom.ts` | Zoom, move and tap; and the sums behind it, without a page |

A part on a sheet is a group `<g data-part="<id>">` in the SVG. A part that is not in `parts.json` has its card but is not in the URL.
The window never traps the page: a plain wheel and a finger on the whole sheet scroll on. `public/third-party-notices.txt` has the licences of the fonts and packages that the site ships.

## The documentation pages

They are Starlight's, with two parts replaced: `DocsBar.astro` puts Starlight's search, theme switch and GitHub link in the bar of the site, and
`LightFirst.astro` makes light the first theme. `src/styles/starlight.css` maps our tokens onto Starlight once; `tokens.css` gives them other values in the dark
theme. `src/content/i18n/en.json` names the sidebar "Documentation", because "Main" is the menu of the site.

## The photos, and putting the site online

The photos of the build are never in this repository (owner, 2026-12-14), so that it stays small. They are in a private repository of their own, `onirik-labs/onirik-v0-photos`.
The site reads them from `docs/src/photos/build/`, which git ignores, and `src/build-photos.json` says which step shows which photo.
A build without them works, and leaves them out without an error. So the site that goes online is built on a computer that has them:

1. `make photos` copies them into `docs/src/photos/build/` (27 MB), at the commit that `tools/get_photos.py` names. It needs read access to the photos repository.
   A new photo: commit it there, write the new commit in `tools/get_photos.py`, and name the file in `src/build-photos.json`. No place, camera or date in the file, and no faces.
2. `ONIRIK_SITE_DIR=<checkout of the landing page> make site`. It stops and names the photo if one is missing. Then it gets the scan of the office for the browser simulation
   (`make sim-assets`: a download of 198 MB the first time, which is kept), builds everything and puts it in `dist-site/`:
   the landing page at `/`, this site at `/robot/`, and one `_headers` file for both. It uploads nothing.
3. Look at it as the host will serve it: `npx wrangler@4.148.0 pages dev dist-site`.
4. Upload it. Only the owner does this. A trial at an address of its own: `npx wrangler@4.148.0 pages deploy dist-site --project-name onirik-site --branch trial`.
   The real one: the same with `--branch main`.

The host keeps only the files of the last upload. The landing page has a workflow that uploads the landing page alone. It runs only when somebody starts it by hand: after that,
`/robot/` is gone until step 4 runs again. Do not start it once `/robot/` is online.

## Headers and tests

- `public/_headers` holds the security headers for the host (Cloudflare). Its paths are the addresses that visitors see, so a deployment puts
  `dist` in a folder `robot/` and `_headers` beside that folder.
- The Content-Security-Policy allows our own files and nothing else. `scripts/headers.mjs` adds the hashes of what is inline to
  `dist/_headers`, after each build. Setting `element.style.x` in a script is fine. A `style="..."` in HTML that a script writes is blocked.
- `make docs && make docs-test` opens the built site at `/robot/` with these headers. Add `tests/<page>.spec.ts` and import `test` and `expect` from
  `./site.ts`: a test then also fails on a console error, a policy violation or a request to another host. Every spec runs at 1440 and at 390 pixels.
  Addresses are relative: `page.goto('drawings/?config=v0')`.
- The robot has no module that can be selected yet. `tests/modules.spec.ts` tests the switches on a second build of the site, `.example-site/`, which has the two modules of
  `tools/tests/example_modules.py`. `make docs-test` makes it when a source is newer.
- `PORT` chooses the port; without it a free one is taken. `PLAYWRIGHT_BROWSERS_PATH` is where Chromium is, if it is not in the usual place.
- `tests/*.test.ts` run in plain Node, with `make test-docs`.

## The whole journey on one port

`make serve` runs `tools/serve.py` (standard library only) at `http://127.0.0.1:8140`. `make journey-test` tests it with `docs/journey/*.spec.ts`.

| Address | From |
|---|---|
| `/` | The main site checkout: `--site`, else `$ONIRIK_SITE_DIR`, else the folder `site` beside this repository |
| `/robot/` (`/robot` redirects) | `docs/dist` (`--docs`) |

- Each site gets the headers of its own `_headers`, so a Content-Security-Policy mistake shows up here. `Strict-Transport-Security` is the one header left out: it means nothing on plain http.
- Of the main site only the files its deploy copies are served (`MAIN_FILES` in `tools/serve.py`). A test compares that list with its `deploy.yml`. Everything else, such as the demo, the design explorations, `scripts/`, `.git`, is a 404.
- The simple rules in the main site's `_redirects` work: exact paths that lead to a page of the same site. `/products/`, an old address, leads to `/#robot`.
- It listens on 127.0.0.1 only, answers only to the host names `127.0.0.1` and `localhost`, and serves no directory listing and nothing outside the two folders.
- If the port is taken it says so and exits with an error. It never stops another program. `--port 0` takes a free port; `make serve SERVE_ARGS="--port 8141"` passes options.
- If `docs/dist` or the main site is missing, its part answers with a short page that says what to do, and the other part still works.
- `make journey-test` starts its own server on a free port. If there is no main site checkout (as in CI), it skips the landing steps and the comparison of the bars, says so, and runs the rest.

## Other
- `llms.txt` is generated for coding agents and AI search. The landing page has its own at `/llms.txt`, written by hand.
- What search engines and AI agents read in the head of a page is in `src/scripts/structured.ts`: the share picture and the schema.org data. `src/routeData.ts` puts it on the documentation pages, `src/layouts/Experience.astro` on the robot pages. `tests/head.spec.ts` checks every page of the sitemap. A description has 50 to 170 characters.
- `make site` stops if `llms.txt` or a sitemap names an address that does not exist.
- Each page has "Edit this page" and "Last updated", so docs stay in sync with the code.
