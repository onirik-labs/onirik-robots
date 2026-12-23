# Simulation
Models of the robot for the MuJoCo simulator, and a simulation around them that runs on your computer.

- `generated/` — the robot as `<configuration>.xml` (MJCF) and `<configuration>.urdf`, made from `hardware/robot.yaml` by
  `make gen-models`. `index.json` lists the files and the joint, actuator and site names. Do not edit these by hand.

- `oniri_sim/` — the robot in a scene: floor, strips, a ramp, a load, a warehouse with a 3.0 m and a 1.8 m aisle, a person and a pallet jack. It takes the robot from
  `hardware/robot.yaml` and measures how it stands, stops, crosses strips and turns, and what its lidar and camera see. `make pack` puts the results on a page.
- `tests/` — `make test-sim` compares `oniri_sim` with the results of the first simulation of this robot, revision K5, on the K5 robot frozen in `tests/k5/`.
  Tolerances are in `k5.py`, with the reason for each. It also compares the robot of today, K6.1, with its own baseline in `k6_1.py`; `tests/measure.py` prints such a baseline.
- `assets/warehouse/` — boxes, bins and a pallet jack by Amazon Web Services, licence MIT-0.
- `assets/office/world.json` — the walls, obstacles and start of the scanned office of the browser simulation, made once from the scan by
  `browser/office.py world`. The scan is Neverwhere `hurdle_226` (MIT), the one nav-rs's agentic-sim demo uses.
- `browser/` — the browser simulation of the page Simulate and of "Try the robot in your browser":
  - `generated/`: its scenes, the generated robot in the warehouse of `oniri_sim/warehouse.py` and in the scanned office. `make gen-browser`
    writes them (`oniri_sim/browser.py` says what it adds to the robot); do not edit them.
  - `office.py`, `occupancy.py`: the scan of the office into the splat and `world.json` (`make sim-assets`). `occupancy.py` is nav-rs's.
    The splat is the scan's trained model with its colour by direction, less its floaters; `spz.mjs` writes it with Spark's encoder.
  - `assets/`: the scan and the splat (`office.spz`, 14 MB). Not in git: `make sim-assets` downloads the scan (198 MB) and checks it.
  - `navwasm/`, `onirik_nav.wasm`: nav-rs for the browser (`make sim-nav`). The `.wasm` is in git, so that the site builds without Rust.
  The page's code is `docs/src/scripts/sim/` and `docs/src/components/BrowserSimulation.astro`.

Planned, not built yet:
- Test sites with aisles, pallets and doors, to try rounds and change detection without hardware
- In the browser: a round, a moved pallet and the change report; the robot finding its own position

The MJCF files hold only the robot. A scene adds the floor and the light. MuJoCo uses the higher friction of the two
touching surfaces, and its default is 1, so give the floor a lower value if the wheel friction in `robot.yaml` is to count.

The URDF and MJCF joints, bodies and sensor frames have the same names. To load a URDF in MuJoCo, set `fusestatic` to false:
by default MuJoCo fixes the base to the world and drops its mass.
