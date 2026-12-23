---
title: Troubleshooting
description: What to do when the picture is old, the robot will not arm, the camera is missing, the controller is lost, or the robot disarms by itself.
---

Find what you see, then do the steps in order. If a step makes the robot move in a way you do not expect, press the AC button of the Anker.

## Old picture

**You see:** the picture or the status in Foxglove does not move, or it is seconds behind. The drive screen says **NO DATA**.

1. Never steer from an old picture. Never judge from it that the robot is safe to touch.
2. If the robot is armed and you are not sure what it does, press the AC button.
3. In Foxglove, open the connection again.
4. Check that the tunnel is still open. Open it again if it closed.
5. Close every other Foxglove window. While the robot is armed, connect one client only.

A slow network, or a second client, makes the picture old.

## Will not arm

**You see:** after Menu and LB, or ENABLE motors, the robot stays **DISARMED**.

1. Wait 11 s. The checks before the arm take that long.
2. Hold Menu and LB again for 1 s. Keep both sticks in the middle. Press LB fresh: a LB held from before does not count.
3. Did somebody press B, or space? After a stop, Foxglove cannot arm. Arm from the controller with Menu and LB, or with R in the drive screen.
4. On the robot, run `scripts/mode.sh status`. If it says `listen: cannot arm`, the robot is in a test mode. `scripts/mode.sh boot` goes back to normal.
5. Read the last action on the drive screen. It says why the arm was refused.
6. A driver shows an error: hold View for 1 s to clear it, then arm again. Clear works only while disarmed.
7. The refusal names `endpoint 226`, `392` or `300`: the motor drivers kept settings from a crash. Press the AC button, wait, and switch on again. The drivers then start from their saved settings.

## Camera missing

**You see:** no camera picture in Foxglove, or no objects.

The robot drives without the camera. A missing camera never stops the wheels.

1. On the robot, run `scripts/deploy.sh check`. It needs `camera up`. If it fails, wait 30 s and run it again.
2. A camera that is off fails the check. The robot can still be armed and drive.
3. Check the power and the cable of the camera.
4. Read the camera lines of the robot app's log: `journalctl --user-unit oniri -n 50`.
5. The install said `no camera library`: the robot app was built without the camera. Install the camera library, then install the app again.
6. No objects, but a picture: the install said `no object model`. Place the model file, then install again.

## Controller lost

**You see:** the drive screen says `controller lost: release LB`, or `controller not seen`.

The robot slows down and stops. It stays armed, and it disarms 60 s after the last command.

1. Let go of LB.
2. Press LB again. Only a new press drives.
3. `controller not seen: not on the laptop`: check the dongle, the batteries and the pairing. See [Controller on a laptop](../controller/).
4. `pad.py and this twin do not match`: the laptop and the robot run other versions. See [After each update](../after-update/).
5. `Address already in use` when you start `pad.py`: the last drive program still runs on the robot. Wait 15 s, then start again.

**You see:** the drive screen says `controller silent N s: batteries? SPACE stops`.

This is not a lost controller. The robot may still drive at the last speed.

1. Press space in the drive screen, or press the AC button.
2. Change the batteries of the controller.

[Drive the robot](../../start-here/drive-robot/#if-the-controller-dies) explains why.

## Disarms by itself

**You see:** the robot was armed, and now it shows **DISARMED**.

1. Read the last disarm on the drive screen, or in the status in Foxglove. It names the cause.
2. `cmd_timeout`: nobody sent a command for 60 s. Arm again.
3. A STOP: somebody pressed B or space. Arm again from the controller or the drive screen.
4. `too fast`: a wheel turned faster than the robot allows. Lower the speed limit before you drive again.
5. A voltage or current fault: stop driving. Check the battery and the wiring.

After any disarm the wheels roll on: the motors do not brake. Keep the hand at the AC button.
