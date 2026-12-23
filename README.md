<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/logo-dark.svg">
  <img src="docs/readme/logo.svg" alt="Onirik" width="220">
</picture>

# Onirik V0

**Give your AI agent a body in the real world.**

The first open-source line of robots from Onirik Labs, made for AI agents to see through and drive, within limits you set.

`In development` · `One robot is built` · `Design: CERN-OHL-W-2.0` · `Software: Apache-2.0`

[Website](https://oniriklabs.ai) ·
[Try it in your browser](https://oniriklabs.ai/robot/simulate/) ·
[Docs](https://oniriklabs.ai/robot/) ·
[Build it](https://oniriklabs.ai/robot/start-here/build-robot/) ·
[Parts list](hardware/bom.csv) ·
[Drawings](https://oniriklabs.ai/robot/drawings/) ·
[Roadmap](https://oniriklabs.ai/robot/roadmap/) ·
[Contribute](CONTRIBUTING.md)

<img src="docs/readme/drawing.webp" alt="Line drawing of Onirik V0 with its parts named: AI camera, lidar, power station and two driven wheels. It is 705 x 584 x 535 mm." width="620">

</div>

Onirik V0 is a robot base for indoor floors: a welded frame, two driven wheels, a power station, a computer, a depth camera and a lidar.
[Onirik Labs](https://oniriklabs.ai) makes it in Barcelona. This repository has its design, its build guides, its simulation models and the code of its site.

| [![Photo of Onirik V0 on a floor: an open metal frame on two driven wheels and two casters, with the camera at the front, the power station and the wiring inside.](docs/readme/real.webp)](https://oniriklabs.ai/robot/start-here/today/) | [![Moving picture of the simulation page: the model of Onirik V0 drives round a box in a warehouse by itself, with its route, the map that it makes and the view of its camera.](docs/readme/simulation.webp)](https://oniriklabs.ai/robot/simulate/) |
| :---: | :---: |
| **The robot we built.** It drives by hand, with a game controller. | **[Drive it in your browser](https://oniriklabs.ai/robot/simulate/).** Or press Explore, and it maps a warehouse with its lidar. A simulation of the design, with nothing to install. The moving picture runs at three times the real speed. |

> [!IMPORTANT]
> **Can I build one? The robot yes, but it will not drive yet.**
> We have built one, and the guides show how. Some sizes are still "To be confirmed", and the drawings are a draft: ask us before you cut, at [hello@oniriklabs.ai](mailto:hello@oniriklabs.ai).
> The software that drives the robot is not public yet, so do not buy parts only to drive it now.

> [!CAUTION]
> **Safety.** Onirik V0 is a prototype for developers and labs, without a safety certification. It does not stop for people or obstacles, and it has no brake.
> Two people are at every drive. The build has mains voltage in it: an electrician does that side. Read the [floor rule](https://oniriklabs.ai/robot/operate/floor-rule/).

## The robot in numbers
<!-- SPECS_TABLE_START -->
| | |
|---|---|
| Size | 705 × 584 × 535 mm, length × width × height (estimate) |
| Mass | 35.2 kg (estimate) |
| Drive | Differential drive, two hub motors, 180 mm wheels |
| Battery | Anker SOLIX C300, 288 Wh |
| Computer | NVIDIA Jetson Orin Nano developer kit |
| 2D lidar | Slamtec RPLIDAR C1 |
| RGB-D camera | Luxonis OAK 4 D Pro, wide lens |
| Cost of the parts | 3,026.47 EUR, and 6 parts have no price yet |
<!-- SPECS_TABLE_END -->

Every number, and where it comes from: [hardware specs](https://oniriklabs.ai/robot/reference/specs/).

## What works, and what does not yet

| | Status | Read on |
|---|---|---|
| Frame, wheels, power and computer | Built | [Build the chassis](https://oniriklabs.ai/robot/start-here/build-v0/), [wire it](https://oniriklabs.ai/robot/start-here/wire-v0/) |
| Driving by hand, with a game controller | Works | [Drive the robot](https://oniriklabs.ai/robot/start-here/drive-robot/) |
| The camera names each object and measures how far away it is | Works | [Sensors](https://oniriklabs.ai/robot/reference/sensors/) |
| The lidar measures the distance all the way round | Works | [Sensors](https://oniriklabs.ai/robot/reference/sensors/) |
| Live view in Foxglove | Works | [Architecture](https://oniriklabs.ai/robot/explanation/architecture/) |
| Its position, its wheels and its lidar as ROS 2 topics, over Zenoh | Works. Not tested yet with a real ROS 2 install | [What the robot is today](https://oniriklabs.ai/robot/start-here/today/) |
| The robot in your browser: drive the model, or let it map a warehouse | Works. A simulation of the design | [Try it](https://oniriklabs.ai/robot/simulate/) |
| Your AI agent reads the robot and drives it (MCP), within the limits a person sets | In development | [What comes next](https://oniriklabs.ai/robot/roadmap/) |
| A map, and driving a route by itself | Not built yet | [What comes next](https://oniriklabs.ai/robot/roadmap/) |
| Stopping for people and obstacles by itself | Not built yet | [What the robot is today](https://oniriklabs.ai/robot/start-here/today/) |
| Sensor mast, arms and other tools | Later versions | |

## Try it without a robot

- **Drive it in your browser**, with nothing to install: <https://oniriklabs.ai/robot/simulate/>. It is the model of the design in a simulated warehouse, not the real robot.
- **Turn it in 3D** and take it apart: <https://oniriklabs.ai/robot/>. The drawings and all guides are there too.
- **Open the CAD files**: the [whole robot](hardware/generated/v0.step), or [each part](hardware/generated/parts), as STEP.
- **Use the models**: MuJoCo and URDF files are in [`simulation/generated`](simulation/generated).

<div align="center">
<img src="docs/readme/model.webp" alt="3D model of Onirik V0: an open metal frame on two driven wheels and two casters, with the power station, the wiring, the camera and the lidar." width="520">
<br><sub>The 3D model. It is a picture made from the CAD files, not a photo.</sub>
</div>

## Build one

| Part | Guide |
|---|---|
| Before you start: what each part needs, and when it ends | [Build Onirik V0](https://oniriklabs.ai/robot/start-here/build-robot/) |
| What to buy | [Parts list](https://oniriklabs.ai/robot/reference/bom/), also as [`hardware/bom.csv`](hardware/bom.csv) |
| 1. Build the chassis | [Build the chassis](https://oniriklabs.ai/robot/start-here/build-v0/) |
| 2. Wheels on the table | [The first test of the motor drivers and wheels](https://oniriklabs.ai/robot/start-here/motor-test/) |
| 3. Electrics in the robot | [Last tests on the table](https://oniriklabs.ai/robot/start-here/table-tests/), [fit the parts](https://oniriklabs.ai/robot/start-here/fit-parts/), [wire it](https://oniriklabs.ai/robot/start-here/wire-v0/), [fit the battery](https://oniriklabs.ai/robot/start-here/fit-battery/), [first power](https://oniriklabs.ai/robot/start-here/first-power/) |
| 4. Drive the robot | [Drive the robot](https://oniriklabs.ai/robot/start-here/drive-robot/). It needs the software that is not public yet |

## Work on it on your computer

You need [uv](https://docs.astral.sh/uv/), Node.js (the version in `.nvmrc`), Rust and `make`.

```bash
git clone https://github.com/onirik-labs/onirik-robots.git && cd onirik-robots
make serve   # the first time it installs and builds, which takes some minutes
```

- **See the site as you change it**: <http://127.0.0.1:8140/robot/>. Only the landing page at `/` is not in this repository.
- **Change the design and see what happens**: `make pack CHANGE=<file>` compares your change with the robot of today, in numbers and pictures. See [Try a change](https://oniriklabs.ai/robot/simulation/try-a-change/).
- **Check your work**: `make check && make test`.

## Ways to get one

- **Build it yourself.** Free plans, a parts list and a step-by-step build guide. A built robot from us is a convenience, never a requirement.
- **Customize it.** Another sensor, another size, your own tools on the same frame. We help you.
- **Onirik V0 Pro** (coming soon). A ready-made robot, with professional components, tested by us. We are designing it now: there is no price and no order yet.
- **Robot as a service** (pilot program). We bring the robot, set it up for the job and look after it. We start with a few pilot sites.

Tell us what you need at [oniriklabs.ai](https://oniriklabs.ai), or write to [hello@oniriklabs.ai](mailto:hello@oniriklabs.ai).

## Cost
<!-- BOM_TABLE_START -->
| Build | Parts with a price | Parts without a price yet |
|---|---|---|
| `v0` | 3,026.47 EUR | 6 |
<!-- BOM_TABLE_END -->

Shipping is not included. [`hardware/bom.csv`](hardware/bom.csv) says for each price if it comes from a shop page or is an estimate.

## What is where

| Folder | What it has |
|---|---|
| [`hardware/`](hardware/README.md) | The robot, described once in `robot.yaml`, with its CAD code, parts list, assembly steps and drawings |
| [`simulation/`](simulation/README.md) | The robot in MuJoCo and URDF, its tests, changes to try, and the simulation in the browser |
| [`docs/`](docs/README.md) | The site: the 3D view, the drawings and the guides |
| [`software/`](software) | An early sketch of a robot API. It does not drive the robot |
| [`tools/`](tools) | The programs that make the CAD files, the drawings and the site data from `hardware/` |

What is open and what is not: [the full list](https://oniriklabs.ai/robot/explanation/open-and-closed/).

## Docs

The docs are at <https://oniriklabs.ai/robot/>, with `llms.txt` and a Markdown twin of every build step for AI assistants.
Their source is in [`docs/src/content/docs`](docs/src/content/docs). `make docs` builds them, and `make serve` shows them on your computer.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Coding agents: see [AGENTS.md](AGENTS.md).
Good first help: follow a guide and [tell us where you got stuck](https://github.com/onirik-labs/onirik-robots/issues/new/choose), or send a change to the design with its `make pack` numbers.
If you build one, a [build report](https://github.com/onirik-labs/onirik-robots/issues/new/choose) helps the next builder.
Changes to the power side, the motors or the stop need a review by us before anybody builds them.

## Built with

[kornia-rs](https://github.com/kornia/kornia-rs) and [Copper](https://github.com/copper-project/copper-rs) on the robot, [ODrive](https://odriverobotics.com) in the wheels,
[Foxglove](https://foxglove.dev) for the live view, [MuJoCo](https://mujoco.org) for the simulation, [nav-rs](https://github.com/onirik-labs/nav-rs) for the navigation in the browser simulation
and [build123d](https://github.com/gumyr/build123d) for the CAD.

## License

- Software, site code and simulation models: Apache-2.0 ([`LICENSE`](LICENSE))
- Robot design, CAD and bill of materials: CERN-OHL-W-2.0 ([`hardware/LICENSE`](hardware/LICENSE))
- Text of the documentation: CC BY-SA 4.0 ([`docs/src/content/LICENSE`](docs/src/content/LICENSE))

[`LICENSING.md`](LICENSING.md) says which folder has which licence. The names Onirik and Onirik V0 and the logos are not covered.
