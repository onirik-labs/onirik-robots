---
title: After each update
description: Update the robot app and the laptop tools of the robot. They are updated separately.
---

A new version of the robot software has two parts that you update separately:

- **The robot app**, on the robot. The install script builds it, installs it and starts it.
- **The laptop tools**: the drive program `oniri-tui` on the robot, and your copy of the software on the laptop with `scripts/pad.py` and the Foxglove layout. The install script does not update them.

The drive program, `pad.py` and the robot app must all come from the same version. Nothing checks this for you: the drive program refuses `pad.py` only when the controller link between them changed. Build the drive program again after each update.

## On the robot

1. Check that nobody drives and that the robot is disarmed: the last line of `scripts/mode.sh status` starts with `disarmed`, or says `listen: cannot arm` or `no app runs`. The install restarts the app, and it does not check this for you. Tell the others that the robot is being updated.
2. In the folder of the robot software, get the new version: `git pull`.
3. Install the robot app: `scripts/deploy.sh`. It builds, installs and starts the app, disarmed. If it says that `oniri-mode` runs, the robot is in a test mode: run `scripts/mode.sh boot` first, then install again.
4. Check it: `scripts/deploy.sh check`. Its last line starts with `OK:`.
5. Build the drive program again: `cargo build --release -j4 --features twin --bin oniri-tui`. Do not use more than 4 jobs: the robot runs out of memory beside the robot app.

To install without a start, use `scripts/deploy.sh --no-start`. After a kernel update, run `sudo scripts/deploy.sh system` once more: it sets up the CAN line and the lidar.

## On the laptop

1. In your copy of the robot software, get the same version: `git pull`.
2. Check that both copies are at the same version: `git rev-parse HEAD` prints the same on the laptop and on the robot.
3. If the layout file `deploy/foxglove/oniri.json` changed, import it again in Foxglove.

## Before you drive

A new build keeps its wheels up until a person has checked it: arm, drive both ways, stop, disarm. See the [floor rule](../floor-rule/#a-new-build-keeps-its-wheels-up).

The install keeps no older version. To go back, install the older version the same way.
