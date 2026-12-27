---
title: Try a change
description: Change the robot on your computer, see what it does to the weight, the stopping distance and the price, and then keep it or drop it.
---

You do not need to change the robot to find out what a change does. Write the change in a small file, and `make pack` builds a page with the robot of today next to the changed one. Nothing in the robot description changes until you accept it.

The page is a **build pack**. It stays on your computer and is not part of this site.

## Before you start

- You need a copy of [the repository](https://github.com/onirik-labs/onirik-robots), [uv](https://docs.astral.sh/uv/) for Python, and Node for the 3D view.
- You need 4 GB of free memory, and patience: the first pack takes five to ten minutes on a laptop. The next one is faster, because results that did not change are kept.

## 1. Write the change

Make a file in `simulation/changes/`. This one moves the battery:

```yaml
title: Move the battery 30 mm forward
reason: Farther forward, more weight is on the drive wheels, and the robot tips forward earlier when it brakes.
robot:
  set:
    /components/battery/mount/xyz_m/0: -0.180
```

`robot` changes values of `hardware/robot.yaml`. A value has an address, with a `/` for each level. The last part can be a place in a list: here `0` is the first number of `xyz_m`, the distance forward. Lengths are in metres.

`bom` changes the parts list, `hardware/bom.csv`. A row has the name in its first column. Both can `set`, `add` and `remove`:

```yaml
title: Add a second battery
reason: To drive longer
robot:
  add:
    /components/battery_2:
      name: Second battery
      system: power
      status: estimate
      size_m: [0.08, 0.10, 0.10]
      mount: { parent: floor_plate, xyz_m: [0.240, 0.055, 0], rpy_deg: [0, 0, 0] }
      mass: { status: estimate, kg: 3.0 }
      bom: [battery_2]
bom:
  add:
    - { id: battery_2, part: A second battery, qty: 1, unit_price_eur: 200, price_status: estimate }
  set:
    strap: { qty: 2 }
```

To take something out, name it: `remove: [/components/wiring/note]` for the robot, and `remove: [mesh]` for a row. If you do not know a number, write `TBD`. The page then says "not known yet".

## 2. Look at the result

```sh
make pack CHANGE=simulation/changes/battery-30-mm-forward.yaml
```

The quick checks come first. They say in a second if a value has a wrong address, if two parts are in the same place, what the robot weighs, and if it falls over. Then the simulation runs for both robots.

`FAST=1` leaves out the pictures and the films:

```sh
make pack FAST=1 CHANGE=simulation/changes/battery-30-mm-forward.yaml
```

At the end you get the place of the page, in `packs/`. Open the file, or run `make serve` and go to `/robot/packs/`. On the page:

- **What changes**, and parts that are now in the way of each other
- **Key numbers**: weight, when it starts to tip, how far it needs to stop, how far it rolls on without power, what strips it crosses
- **With a load**, from 10 to 40 kg
- **Safety limits** that follow from these numbers, each with its rule
- **3D view** with a switch between both robots, pictures and films
- **Parts and cost**, **weight budget**, and what the **camera and lidar** see

`make pack` without a change makes the same page for the robot of today.

:::caution
The results come from a simulation, and no real robot has been compared with it yet. Use them to choose between two designs, not to decide that something is safe.
:::

## 3. Keep it or drop it

To keep the change:

```sh
make pack-accept CHANGE=simulation/changes/battery-30-mm-forward.yaml
make generate
git diff
```

`make pack-accept` writes the values into `hardware/` and keeps all comments. It does not commit anything. `make generate` then updates the CAD files, the drawings, the models and this site.

To drop it, do nothing. The page is a folder in `packs/` that you can delete.

## With a coding agent

Ask for the goal and not for a value, and ask for the page:

> I want the robot to tip later when it brakes. Write a change file that moves the battery, run `make pack` with `FAST=1`, and tell me what gets better and what gets worse. Do not accept it.

A good answer names the numbers that got worse too. Read the page yourself before you say yes: only a person should decide to run `make pack-accept`. The instructions for agents are in `AGENTS.md`.

## What the simulation does not know

- The strength of the frame, the wheels and the screws
- Flexible parts: tyres, cables, and a load that can slide
- How long the battery lasts
- The real grip of the tyres on your floor. It uses a floor with good grip
