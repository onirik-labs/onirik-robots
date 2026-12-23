# Onirik V0 — implementation plan for coding agents

This file is the brief for Claude Code (or any coding agent) to build out the robot repository.
Read `AGENTS.md` first for the rules. Work phase by phase; each phase ends with its acceptance checks passing in CI.

## Goal

One public repository where the robot is described **once**, as data and code, and everything else —
simulation model, CAD exports, bill of materials, documentation, website numbers — is **generated** from it.
Changing the robot design means editing one source file and running one command; every artefact and
every doc page updates, and CI fails if anything is out of sync.

## Principles

1. **Single source of truth.** `hardware/robot.yaml` (parameters) + `hardware/cad/` (parametric CAD in code)
   + `hardware/bom.csv` (parts and prices). Nothing derived is edited by hand.
2. **Everything generated is reproducible.** `make generate` rebuilds all derived files; `make check`
   fails if the committed derived files differ from a fresh generation.
3. **Same API for simulation and hardware.** `onirik-api` exposes one `Robot` trait with two backends.
4. **Docs are executable.** Every tutorial is also a test that runs against the simulation in CI.
5. **Open by default.** Software, site code and simulation models Apache-2.0, hardware CERN-OHL-W-2.0, text of the docs CC BY-SA 4.0 (`LICENSING.md`).
6. **Agent-friendly.** Small files, clear entry points, one command per workflow, machine-readable
   descriptions (`robot.yaml`, `llms.txt`, MCP server), and recipes in `AGENTS.md` for common changes.

## Target repository layout

```
oniri/
├── CLAUDE.md                 # points agents to AGENTS.md
├── AGENTS.md                 # rules + recipes for common changes
├── Makefile                  # generate, check, test, docs, sim
├── hardware/
│   ├── robot.yaml            # SOURCE: dimensions, mass, wheels, sensors, mounts, modules
│   ├── bom.csv               # SOURCE: parts, qty, price, supplier, link, module
│   ├── cad/                  # SOURCE: parametric CAD in Python (build123d), reads robot.yaml
│   │   ├── base.py
│   │   └── modules/{sensor_head.py, mast.py}
│   ├── generated/            # DERIVED: STEP, STL, glTF (do not edit)
│   └── assembly/             # assembly guide steps (markdown + images)
├── simulation/
│   ├── generated/            # DERIVED: <config>.xml (MJCF) and <config>.urdf from robot.yaml
│   ├── scenes/               # warehouse scenes (MJCF) + change scripts
│   └── browser/              # browser simulation (MuJoCo WASM)
├── software/                 # Rust workspace
│   ├── onirik-api/            # Robot trait, types (Check, Change, Report)
│   ├── oniri-sim/            # simulation backend (MuJoCo)
│   ├── oniri-hw/             # hardware backend
│   ├── onirik-mcp/            # MCP server wrapping onirik-api
│   └── examples/             # runnable examples, also used by docs
├── tools/
│   ├── gen_mjcf.py           # robot.yaml -> simulation/generated/<config>.xml and .urdf
│   ├── gen_cad.py            # runs hardware/cad -> hardware/generated/*
│   ├── check.py              # make check: is every derived file up to date?
│   ├── gen_docs_data.py      # robot.yaml + bom.csv -> docs/src/data/*.json
│   ├── bom_table.py          # bom.csv -> README cost table (called by gen_docs_data.py)
│   └── specs_table.py        # the specs of the site -> README key numbers (called by gen_docs_data.py)
├── docs/                     # Starlight site (Diátaxis: start-here, guides, reference, explanation)
│   └── src/
│       ├── components/       # RunViewer, RobotExplorer, ModuleConfigurator, BrowserSimulation, Playground
│       └── data/             # DERIVED JSON consumed by components
└── .github/workflows/        # ci.yml (check, rust, docs)
```

## `hardware/robot.yaml` — the robot, as data

Every physical parameter the CAD, simulation and docs need. The file's header explains its units, axes, `status` and `TBD`;
`hardware/robot.schema.json` defines its shape and `make validate` checks it. Totals are derived, never typed.

## Phases

### Phase 1 — Single source of truth and generators
- Create `hardware/robot.yaml` with the schema above and a JSON Schema in `hardware/robot.schema.json`.
- `tools/gen_mjcf.py`: generate `simulation/generated/<config>.xml` (MuJoCo) and `<config>.urdf` from `robot.yaml`, one pair per configuration.
- `hardware/cad/*.py` with build123d, parameterised by `robot.yaml`; `tools/gen_cad.py` exports STEP, STL and glTF to `hardware/generated/`.
- `tools/gen_docs_data.py`: write `docs/src/data/robot.json` and `docs/src/data/bom.json`.
- `Makefile`: `generate`, `check` (regenerate into a temp dir and diff), `test`, `docs`, `sim`.
- **Accept when:** changing the wheel diameter and running `make generate` updates MJCF, CAD exports, docs data and README cost table; `make check` fails if a derived file is stale.

### Phase 2 — Simulation backend and browser simulation (MVP)
- `oniri-sim`: implement `Robot` for MuJoCo (Rust bindings if mature; otherwise a Python MuJoCo process bridged over Zenoh or copper-rs — choose and document in `docs/explanation/architecture`).
- Warehouse scene in `simulation/scenes/warehouse_small.xml` and a change script that moves pallets, blocks an exit, adds a box.
- Lidar via MuJoCo ray casting; RGB-D via offscreen rendering.
- `examples/first_round`: map, run round, apply changes, run again, print the change report.
- **Accept when:** `make sim` runs the example end to end headless in CI and detects at least the staged changes.

### Phase 3 — Interactive docs components (in this order)
1. **RunViewer**: embed the Rerun web viewer; recordings (`.rrd`) from simulation runs generated in CI and from real runs uploaded to releases. Side-by-side sim/real mode.
2. **RobotExplorer**: `<model-viewer>` (or three.js) loading `hardware/generated/robot.glb`; clicking a part shows its BOM row from `bom.json` and links its STEP file; exploded view toggle.
3. **ModuleConfigurator**: choose modules from `robot.yaml`; live parts list and total from `bom.json`; export CSV.
4. **BrowserSimulation**: MuJoCo WASM build of the same scene; "Run" buttons in tutorials.
5. **Playground**: edit an example and run it against the browser simulation (onirik-api compiled to WASM, or Python bindings via Pyodide).
- **Accept when:** each component renders on its reference page with generated data, and the docs build in CI.

### Phase 4 — Executable docs
- Each tutorial under `docs/src/content/docs/start-here/` declares its example (`example: first_round` in frontmatter).
- CI runs every declared example against the simulation; build fails if one fails.
- `Reference → Simulation vs real` table generated from `robot.yaml` plus measured values in `hardware/calibration.yaml`.
- **Accept when:** breaking an example makes the docs workflow fail.

### Phase 5 — Agents
- `onirik-mcp`: tools `map_site`, `run_round`, `add_check`, `get_report` against sim or hardware (choose with a flag).
- Docs MCP or `llms.txt` (already generated by Starlight plugin) kept current.
- `AGENTS.md` recipes (below) tested by asking an agent to perform each one in CI-free dry runs.
- **Accept when:** an agent can connect to `onirik-mcp` with the simulation and complete a round from a plain-language instruction.

### Visual identity (applies to every phase)
- Docs must look like the website: use `docs/src/styles/tokens.css` and follow `docs/dev/DESIGN.md`.
- Every interactive component (BOM table, 3D viewer, browser simulation, Rerun viewer) uses the `--oni-*` tokens,
  the panel/card radii, and pill-shaped buttons. Acceptance: `make docs` builds, and no hex colour appears
  in `docs/src/components/` (`grep -rE '#[0-9A-Fa-f]{6}' docs/src/components` returns nothing).

## Out of scope for now
- Onirik's closed service (site memory across rounds, fleet management, morning report service) — lives in a private repo.
- Customer site data of any kind.

## Definition of done for every PR
- `make check` and `make test` pass; docs build.
- Derived files regenerated, not hand-edited.
- New parameters added to `robot.yaml` + schema, and documented in `Reference → Hardware specs`.
