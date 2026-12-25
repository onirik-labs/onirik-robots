# nav-rs for the browser simulator

A small Rust crate that compiles [nav-rs](https://github.com/onirik-labs/nav-rs) to WebAssembly for
the browser simulation (the page Simulate). It follows nav-rs's `bring_your_own_loop` example: the page owns the physics and the
lidar; this crate owns the map and the navigation.

- **Mapping:** `nav_rs::mapping::Mapper` turns 2D range scans into nav-rs's int8 log-odds grid.
- **Every 50 ms tick:**
  - a costmap crop round the base;
  - the controller, nav-rs's `LegFollower`: straight legs, a turn on the spot at a corner, round it where there is room;
  - the guard on every twist;
  - a replan when the kept path is blocked, or after 20 guard stops in a row.
- **Paths:** nav-rs's `SpinAStar`, which searches headings too. The base is long, and a whole turn needs 1.2 m; this finds a way
  with part turns where that does not fit. It never drives backwards.
- **Goals:** a clicked place, with any heading (NaN), or nav-rs's `Explorer`: the edge of the seen floor that shows the most for the
  time it takes, one after the other. A goal is dropped as soon as its edge has been seen from afar.
- **Floor to explore** is as wide as the base (`wide_floor`). The lidar sees through the slits between the pallets of a rack, and
  without this rule Explore drives to and fro before them.
- **Footprint:** v0 as built (rev K6.1) round its drive axle: 466 mm behind, 212 mm ahead (the
  camera), ±292 mm (the tyres), plus nav-rs's 35 mm padding. Typed in `src/lib.rs`: change it with the robot.
- **Unknown space:** the planner goes through floor no scan has seen too, at a cost, so seen floor
  is preferred: a click on unseen floor sends the robot that way, and the path is planned again when
  the scans show something on it. The guard lets unknown cells by, because the robot's own frame
  hides most of what is behind it. A disc of 0.8 m round the start is free from the outset, because
  the robot stands there.
- **A refused goal says why:** `nav_goal` returns minus nav-rs's `PlanError` code (the goal too near
  an obstacle, no way there, no room to turn, off the map), and the page shows it. A goal too near
  something moves up to 0.5 m to where the base fits. The page tries other headings for a click
  whose own has no room.
- **Exploring ends "blocked", not "map complete",** when there is more to see and no plan leads there from
  where the base stands (`nav_explore` returns -1): no room for even a part of a turn, and the controller cannot back out.

The ABI is plain `extern "C"` on numbers and pointers into the module's memory, so the build needs no
wasm-bindgen and the `.wasm` imports nothing. `docs/src/scripts/sim/nav.js` wraps it.

## Build

```sh
rustup target add wasm32-unknown-unknown     # once
make sim-nav                                  # builds and copies to simulation/browser/onirik_nav.wasm (~270 kB)
```

nav-rs is pinned in `Cargo.toml` by commit: its main of 2026-12-25 (81663a3), as `SpinAStar`, `LegFollower` and `Explorer` are in no
release yet. Pin the release once there is one. cargo fetches it through the git CLI
(`.cargo/config.toml`); that was needed while the repo was private and is harmless now that it is public.

## Test

```sh
cd simulation/browser/navwasm && cargo test --release
```

`tests/loop.rs` runs the same code natively on a kinematic base in nav-rs's two-room test map, with
scans ray-marched through the true map. It checks that:
- the robot reaches a goal in a room it has seen, without touching a wall;
- it drives to a goal in a room no scan has seen yet, through the door;
- it leaves a corner that has no room for a whole turn;
- a drive of more than a minute is not given up;
- a place without a heading is reached, facing the way it came;
- floor seen through a slit is not explored, floor behind a door is;
- a goal in a wall moves to where the base fits, and one off the map is refused;
- exploring maps over 90 % of the free floor with no contact.

## Not done yet

- **No localisation:** the page hands nav-rs the robot's true pose from MuJoCo. Next steps are
  wheel odometry (`nav-odometry`) and nav-rs's scan-matching localiser.
- **The scan:** with the C1 (default) it's the lidar's own plane, at 216 mm, binned to 0.5° every 0.1 s. Each
  point is placed from where the lidar was when it cast the ray, so a turn does not smear the walls.
  With `?lidar=mid360` the page cuts it from the 3D points: hits 5 to 75 cm above the floor. nav-rs has no 3D costmap layer, so overhanging loads above
  75 cm aren't obstacles to it (the robot is 49 cm tall).
