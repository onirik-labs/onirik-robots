---
title: Daily card
description: Switch on, check, drive, switch off. The short list for every day with the robot.
---

The short list for every day. The [first run](../first-run/) sets up the laptop once.

## Switch on

1. Check that the battery is not charging. Never drive while it charges.
2. Switch the robot on as in [Drive the robot](../../start-here/drive-robot/#switch-on).
3. Wait until the robot shows **disarmed**: in Foxglove, or with `scripts/mode.sh status` on the robot.

:::caution[To be confirmed]
The switch-on order and the switch-off order. Onirik has not confirmed them yet.
:::

## Check

1. Clear 3 m around the robot. No other people, no pets, no low objects.
2. A second person stays beside the robot with a hand at the AC button of the Anker, clear of the wheels.
3. No USB cable is in a motor driver.
4. Is this a new build? Then the wheels stay up until it is checked: see the [floor rule](../floor-rule/).
5. Close every web browser on the laptop first, and keep them closed while the tunnel is open. Then open the tunnel, Foxglove and the drive program, as in the [first run](../first-run/).
6. The drive screen shows **DISARMED** and `controller connected, LB up`.
7. The camera picture in Foxglove moves. A still picture is an old one: see [Troubleshooting](../troubleshooting/#old-picture).
8. Read the speed limit on the drive screen. It is 0.028 m/s at every start. Never set it above 0.3 m/s: the software accepts more, but that is not allowed on the floor.

## Drive

1. Arm: hold Menu and LB for 1 s, with both sticks in the middle.
2. Wait for **ARMED**, about 11 s.
3. Hold LB and use the sticks. Let go of LB to stop.
4. When the robot stands, press B to disarm.
5. If the screen shows `controller silent`, press space in the drive screen, or the AC button. The robot may still drive: see [Drive the robot](../../start-here/drive-robot/#if-the-controller-dies).

## Switch off

1. Let go of LB. When the robot stands, press B. The screen shows **DISARMED**.
2. Press `q` in the drive screen.
3. Close Foxglove, then the tunnel with Ctrl-C.
4. Switch the robot off.

:::caution[To be confirmed]
How to charge the battery, and when. Onirik has not written this down yet. The rule that holds today: never drive while it charges.
:::
