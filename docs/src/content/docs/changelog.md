---
title: Changelog
description: What changed in Onirik V0, its design files and its documentation, release by release.
---

## 2026-12

- The robot has a new name: Onirik V0. Before, it was Oniri. The commands of the robot software keep the old name for now.
- Onirik V0 drives. A person drives it by hand, with a game controller or with Foxglove. [Drive the robot](../start-here/drive-robot/) has the controls and the rules.
- [Operate the robot](../operate/first-run/): the first run from an empty laptop, a daily card, the floor rule, the controller on a laptop, updates and troubleshooting.
- [Try the robot in your browser](../start-here/try-in-browser/): drive the model in a warehouse, or let nav-rs map it. It is a simulation of the design, and no real drive has been compared with it yet.
- Explore in the browser simulation now maps the whole warehouse. Before, it often stopped at a wall or pushed against a pallet that its lidar cannot see. The view stays out of the racks and walls, so the robot stays in sight.
- The depth camera, the lidar and the wheel encoders run on the robot. The camera finds objects with RF-DETR. [Sensors](../reference/sensors/) has their numbers.
- The build follows the robot as it is wired. Each motor driver gets its power from the 24 V supply over its own fuse, with no relay. The supply runs from the AC output of the Anker battery, and its AC button is the stop. Part 3 ends with the first drive.
- The battery stands at the back of the box, as in the first robot, and no longer over the drive axle. In the model, the network switch and the AC adapters move to the front. Less of the weight is on the drive wheels.
- First version of the robot description, with its CAD files, MuJoCo and URDF models, parts list and this site.
- `make pack` shows what a change does to the robot: weight, stopping distance, loads, price, pictures and films. See [Try a change](../simulation/try-a-change/).
- The build has [three parts and a start page](../start-here/build-robot/): the chassis, the wheels on the table, the electrics in the robot. Old links to a step still work.
- The deck plate and the electronics cover are gone. Their design was not finished. The sensor mast is still only an idea.
