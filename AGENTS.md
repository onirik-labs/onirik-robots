# Instructions for coding agents

Read `docs/dev/IMPLEMENTATION_PLAN.md` for the build-out plan. This file is the rules and recipes.

## Sources of truth (edit these)
- `hardware/robot.yaml` — every physical parameter: dimensions, mass, wheels, sensors and their mounts, modules.
  Its header explains units, axes, `status` and `TBD`. `hardware/robot.schema.json` is its JSON Schema.
- `hardware/cad/` — parametric CAD in Python (build123d). Reads `robot.yaml`; never hard-code a dimension.
  `registry.py` turns `robot.yaml` into the one part list that every generator uses.
- `hardware/assembly/build.yaml` — the steps of the build guide, places and sizes that only the workshop needs. A step follows `hardware/assembly/tutorial.schema.json`. `pages` says where each page begins: `start-here/build-v0.mdx` (part 1, the chassis), `fit-parts.mdx` and `fit-battery.mdx` (part 3). `reference/build-notes.mdx` has what the steps use and the drawings. The start page of the three parts is `start-here/build-robot.mdx`.
- `hardware/assembly/es.yaml` — the Spanish words of the drawings and of the page that shows them. The English text is the key, and a missing or unused one stops `make generate`.
  A number never stands in it: use the same `{name}` as the English text. Keep a text as short as the space on the sheet. Nobody who speaks Spanish in a workshop has checked it yet.
- `hardware/assembly/wiring.yaml` — cables, safety rules, driver settings, and the first power test, for the pages `start-here/wire-v0.mdx`
  (its `tutorial`: one cable for each step, `tutorial.schema.json`), `reference/wiring-notes.mdx` and `first-power.mdx`.
  Never remove or soften a safety rule.
- `hardware/assembly/connections.yaml` — every wire of the motor test and of the robot with both of its ends, for the pictures of the steps and the page
  `start-here/connections.mdx`. Its `checklists` and `checks` make the lists to print of the two table guides from the same wires: `first-wheel.mdx` and `table-tests-checklist.mdx`. Colour and size come from `wiring.yaml`. A cable, a step or a terminal without a connection stops `make generate`.
- `hardware/assembly/motor-test.yaml` — the tests on the table, for the pages `start-here/motor-test.mdx` (part 2) and `table-tests.mdx` (start of part 3): at most 2 lines of 12 words for a step, and no box to write into
  (`motor-test.schema.json`), and a source for every detail. Its numbers and commands come from `wiring.yaml`. What nobody has found out stays "Not known".
- `hardware/bom.csv` — parts, quantities, prices, suppliers, module each part belongs to. `robot.yaml` points at its ids with `bom:`.
- `hardware/datasheets.csv` — links to the makers' datasheets, by `bom.csv` id. The site shows them in the key facts, the part cards, the specs and the BOM.
- `software/` — Rust workspace. Perception and geometry come from `kornia-rs`; do not reimplement them.
- `docs/src/content/docs/` — documentation pages (Diátaxis: start-here, guides, reference, explanation).

## Visual identity
- `docs/src/styles/tokens.css` is the only place colours, fonts and radii are defined. Spec and rules: `docs/dev/DESIGN.md`.
- Never hard-code a colour or font in a component or page; use the `--oni-*` variables.

## Tutorials
- Every build, wiring and test tutorial follows `docs/dev/TUTORIALS.md`: picture first, one action per step, about 20 words per step, one "Done when" check, and data that people and AI assistants read alike. Claude Code users: the `tutorial-step` skill in `.claude/skills/` gives the working order.
- The landing page is in another repository and has the same look and the same bar with the menu. Change `docs/src/styles/site-bar.css` or
  `docs/src/components/SiteBar.astro` in both; `make journey-test` fails if the bars differ.

- `simulation/oniri_sim/` — the robot of `robot.yaml` in a scene, and its tests. `simulation/changes/` has changes to try. `simulation/README.md` explains both.
- `simulation/browser/` — the browser simulation of the page Simulate and of "Try the robot in your browser": its scenes are generated (`make gen-browser`), the scan of the office is
  fetched (`make sim-assets`), nav-rs is built to WebAssembly (`make sim-nav`). The page's code is `docs/src/scripts/sim/`. `simulation/README.md` explains it.

## Derived files (never edit by hand)
- `hardware/generated/*` (STEP, STL, glTF, and the SVG, PDF and DXF files in `drawings/`), `simulation/generated/*` (MJCF, URDF), `simulation/browser/generated/*` (the browser scenes),
  `docs/src/data/*` (JSON, and the pictures in `motor-test/`), `docs/public/{site.json,poster.svg,files/}`, the README key numbers and cost table. `docs/README.md` explains the data.
- The other files in `docs/public/` are made by hand and published. They are listed in `HAND_MADE` in `tools/gen_docs_data.py`; `make check` fails on any that is not.
- Regenerate with `make generate`. `make check` fails if any derived file is stale.

## Commands
Python tools run through `uv` (versions pinned in `pyproject.toml` and `uv.lock`); docs need the Node version in `.nvmrc`.

- `make validate` — check `robot.yaml`, `bom.csv` and `datasheets.csv`, and list what is still TBD.
- `make generate` — rebuild all derived files from the sources.
- `make gen-models` — rebuild only `simulation/generated/`.
- `make gen-browser` — rebuild only the browser scenes in `simulation/browser/generated/` (needs MuJoCo; `gen-models` does not).
- `make sim-assets` — download the scan of the office for the browser simulation and write its splat (not in git).
- `make sim-nav` — build nav-rs to WebAssembly for the browser simulation (cargo fetches nav-rs, which is public).
- `make check-model` — load those models in MuJoCo and compare mass, balance and URDF against MJCF with the v0 simulation.
- `make gen-cad` / `make check-cad` — write the CAD files, or read them back and compare them with the sources.
- `make gen-drawings` — write the workshop drawings in English and Spanish, and the PDF packs for the welder. The site serves them from `hardware/generated/drawings`, so there is no copy.
- `make gen-docs` — write the site data, the downloads, and the README key numbers and cost table. It copies the CAD files, so run `make gen-cad` first.
- `make check` — verify the sources, and that every derived file is the one `make generate` writes. It names the files that are not.
- `make test` — Python and Rust tests, and the scripts of the site that need no browser (`make test-docs`).
- `make test-accept` — change a source in a copy of the repo and see that the right files follow.
- `make test-sim` — compare the simulation with the results that the first one has for revision K5, on the K5 robot frozen in `simulation/tests/k5/`,
  and today's robot (K6.1) with its own baseline in `simulation/tests/k6_1.py`. About three minutes with `SIM_JOBS=2`. Never make a tolerance in `k5.py` or `k6_1.py`
  wider to pass: find out why it differs. A changed robot gets a new baseline from `simulation/tests/measure.py`, with predictions written first, in the pull request.
- `make pack` — a page in `packs/` (not in git) with everything about the robot; `CHANGE=<file>` puts a changed copy next to it, `FAST=1` leaves out pictures and films.
- `make pack-accept CHANGE=<file>` — write that change into `hardware/`. It commits nothing.
- `make pack-test` — open every pack in headless Chromium. Run `make pack` first.
- `make docs` — build the site in `docs/dist`, with the Rust API reference in it (needs Node and Rust).
- `make docs-test` — open that build in headless Chromium (`docs/tests/*.spec.ts`). Run `make docs` first, every time.
- `make docs-test-quick` — while iterating: only the specs for what changed (or `SPECS=build,motor-test`), desktop only. Run the full `make docs-test` before any push.
- `make serve` — the whole visitor journey at <http://127.0.0.1:8140>: `/` from the main site, `/robot/` from `docs/dist` (built first if missing or stale).
  The main site is a separate checkout: `ONIRIK_SITE_DIR=<folder>` or `SERVE_ARGS="--site <folder>"` (default: the folder `site` beside this repository). `SERVE_ARGS="--port 8141"` changes the port.
  A taken port is reported, and nothing is stopped. `tools/serve.py` is the server; `docs/README.md` says what it applies and serves.
- `make site` — landing page and `/robot/` in `dist-site/`, ready to upload; it stops if a build photo is missing, because the photos are not in git. It uploads nothing, and neither do you: `docs/README.md`.
- `make photos` — get the build photos from their private repository into `docs/src/photos/build` (needs read access to it). The commit is named in `tools/get_photos.py`.
- `make journey-test` — click through that journey in headless Chromium (`docs/journey/`), on a free port, never 8140. Run `make docs` first. Without a main site checkout its steps are skipped.

## Recipes

**Change a dimension or mass** (e.g. wheel diameter)
1. Edit `hardware/robot.yaml`.
2. `make generate && make check && make test`.
3. If a doc page states the value in prose, replace it with the generated value (docs read `robot.json`).

**Try a change before you make it** (e.g. move the battery)
1. Write `simulation/changes/<name>.yaml`: `title`, `reason`, and `set`, `add` or `remove` under `robot` and `bom`. The page `simulation/try-a-change` has examples. Do not edit `hardware/`.
2. `make pack FAST=1 CHANGE=simulation/changes/<name>.yaml`. Read what it prints: parts in the same place, mass, balance, cost.
3. Tell the person what gets better, what gets worse, and what is `TBD`, and where the page is. A simulation is not a safety case, and the driving rules in `wiring.yaml` stay.
4. Run `make pack-accept` only when a person said yes to this change. Then go on with step 2 of the recipe above.

**Add or move a sensor**
1. Add the part to `bom.csv`.
2. Add an entry under `sensors:` in `robot.yaml` (its key is the id; type, model, mount, housing, sim parameters).
3. If the CAD needs a mount, add it in `hardware/cad/` driven by the new entry.
4. `make generate && make test`. Update `Reference → Simulation vs real` if needed.

**Add a module** (e.g. mast, arm)
1. Add it under `modules:` in `robot.yaml` and its parts to `bom.csv` with `module=<id>`. It needs an interface from
   `interfaces:`; without one it is a `concept` and cannot be selected.
2. Add `hardware/cad/modules/<id>.py` with one builder per part, named after the part id. A hole whose size is `TBD` is not cut;
   `make gen-cad` lists it in the manifest.
3. Add its mass to `MODULE_KG` in `tools/check_model.py`, worked out by hand and not copied from the generated model.
4. Give its parts and rows a step in `hardware/assembly/build.yaml`, and its name a Spanish one in `hardware/assembly/es.yaml`.
5. The configurator, the drawings and the BOM pages pick it up from generated data. `tools/tests/example_modules.py` does all of this with two example modules.

**Change a drawing or its words**
1. Change the drawing in `tools/oniri_gen/drawings.py` or `wiring.py`. Every text goes through `say("...")`, and every part through `sheet.part("<id>")`, so that a tap on the page finds it.
2. Add the Spanish text to `hardware/assembly/es.yaml`. The texts of the page are in `<T en="..." />` and also need one there.
3. `make generate && make test`. Open the PDF of both languages and look at it.

**Change the test of the motor drivers**
1. Change `hardware/assembly/motor-test.yaml`, or a setting in `wiring.yaml`. A person follows this with 230 V on the table: the order of the steps is part of the safety.
2. A picture is a function in `tools/oniri_gen/motor_pictures.py`. Its terminals come from `driver_terminals`. It has classes and no colours, see `docs/src/styles/pictures.css`.
3. On the table each driver has its own +V screw, its own fuse and its own -V screw. No grey blocks. The robot's two studs come in at step 10d, and no step before it names a stud or a block.
4. `done` is the limit that lets a person go on ("Go on only if"). It stands on the step, and its box and the fields of `measure` are in the checklist. Extra checks between steps are in `checks` of `connections.yaml`.
5. `make generate && make test`, then `make docs docs-test`. Look at every step on a phone.

**Add a check type or API function**
`software/` is an early sketch: `onirik-api` (types + `Robot` trait) and `onirik-mcp`. No backend implements it yet.
The software that runs on the robot is in a private repository; never link to it or copy from it here.
1. Extend `onirik-api` (types + `Robot` trait).
2. Expose it in `onirik-mcp` if agents should use it.

## Rules
- Keep PRs small; one concern per PR.
- Never commit secrets, customer site maps, or recorded customer data.
- Nothing about Onirik's closed service (site memory, fleet, report service) goes in this repo.
- Treat this repository as public. No host names, IP or Tailscale addresses, user names, robot logins, photos with faces, or internal security gaps.
- Keep the product name in one place: `robot.yaml: name` and `astro.config.mjs: title`.
- When unsure about a hardware value, leave it as `TBD` in `robot.yaml` and open an issue; do not invent numbers.
