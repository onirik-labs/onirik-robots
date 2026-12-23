---
title: Simulation vs real
description: Each part of the robot, in simulation and on hardware.
---

The repository has MuJoCo models of the robot, and a simulation that measures how it stands, drives and stops, and what its lidar and camera see. It runs on your computer: [Try a change](../../simulation/try-a-change/) explains how. A simulation that your own code can drive is not built yet.

One robot is built. It drives by hand, and its camera and lidar run.

| Part | Simulation | Robot | Notes |
|---|---|---|---|
| Base and wheels | Model, and tests of driving | Runs: driven by hand | No real drive has been compared with the simulation yet |
| Lidar | Distances in a small warehouse | Runs: one scan about 10 times a second | The simulation has no noise |
| Depth camera | Pictures and distances in a small warehouse | Runs: video, depth and objects | The simulation has no noise, and finds no objects |
| Mapping | In the browser simulation: a map from the lidar, with the true position of the robot | Not built yet | [Try the robot in your browser](../../start-here/try-in-browser/) |

[Sensors](../sensors/) has the numbers of the sensors on the robot.

## Model files

The repository has two files for every configuration of the robot, in `simulation/generated/`:

- `<configuration>.xml` for MuJoCo (MJCF)
- `<configuration>.urdf`, the same robot as URDF

`<configuration>` is the id in the address of the robot page: today there is only `v0`. `make gen-models` writes the files from the robot description. `make check-model` loads them in MuJoCo and checks their mass and balance.
