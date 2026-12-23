# Hardware
- `robot.yaml` — the robot, described once: dimensions, masses, sensors, modules. `robot.schema.json` defines its shape.
- `bom.csv` — parts list with prices. `price_status` is `listing` (a shop page shows the price) or `estimate`; unknown values are `TBD`.
- `datasheets.csv` — the maker's own page or PDF for a part that we buy, by its id in `bom.csv`. Open a link before you add it, and check that it is the exact model.
- `cad/` — parametric CAD source. `registry.py` is the one part list behind the CAD, the models and the docs.
  `base.py` and `mounts.py` build the parts that are more than a plain box or cylinder. A module gets a file in `modules/`; there is none yet.
- `assembly/` — how to build the robot: the steps of the guide, the words of the drawings in Spanish, and where to find the guide. It is a draft.
- `generated/` — derived CAD files and workshop drawings, see below. Never edit them by hand.

Run `make validate` after editing `robot.yaml`, `bom.csv` or `datasheets.csv`.

## Generated CAD files

`make gen-cad` writes them and `make check-cad` reads them back and compares them with the sources.

| File in `generated/` | What it holds | Units and axes |
|---|---|---|
| `<config>.step` | One configuration, as a tree `robot / <system> / <part id>` | mm, robot axes |
| `parts/<id>.step` | One part | mm, robot axes, the centre of the part's underside on the origin |
| `robot.glb` | Every part that can be selected, for the robot page | metres, y up |
| `manifest.json` | Hashes of the sources and the files, each part's place and faces, and under `open` the holes that are not cut yet because their size is `TBD` | mm and degrees |

`make gen-drawings` writes `drawings/`. `make check` compares these files byte by byte.

| File in `drawings/` | What it holds |
|---|---|
| `<id>.svg`, `<id>.es.svg` | The drawing of a part or a group, in English and in Spanish. 1 unit is 1 mm on paper |
| `<id>.pdf`, `<id>.es.pdf` | The same, to print on A4. At 100 % it has the scale that it names |
| `<id>.dxf` | The outline of a flat plate, in mm. Words are on the layer `NOTE` |
| `welder-pack.pdf`, `welder-pack.es.pdf` | All sheets for the welder. The plates that must not be cut yet are at the end, after a page that says so |

Robot axes: x forward, y left, z up, origin on the ground under the centre of the frame.

The printed camera bracket is someone else's design. It has no file of its own and appears see-through in the
assembly and the web models, as five boxes estimated from pictures. The printed lidar plate is our design, with its own STEP and STL in `parts/`; nobody has printed it yet.

**Using `robot.glb` on a web page**
- A part is the node with its id; its parent is the node of its system. The root node `robot` holds a rotation of -90 degrees
  about x, which turns z up into the y up of glTF.
- Below the root everything keeps the robot axes. To move a part by the `explode` vector of `registry.py`, add the vector divided
  by 1000 to the `position` of its node.
- In world coordinates, outside the root, forward is +x, up is +y and left is -z.
- The file has the parts of every module. Hide those that are not in the chosen configuration.
