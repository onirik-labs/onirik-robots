---
title: Controller on a laptop
description: Connect an Xbox controller to a Linux laptop for the robot, and check that it works.
---

The controller connects to the laptop, not to the robot. A program on the laptop, `scripts/pad.py`, sends its state to the robot 50 times a second, through SSH.

## What you need

- A laptop with Linux.
- An Xbox controller.
- The Xbox Wireless Adapter, the USB dongle for the controller.

`pad.py` takes only a device named `Microsoft Xbox Controller`, with the buttons and sticks it knows. It refuses any other. We tested the controller through the USB dongle. Other ways to connect it are not tested.

## Install the driver of the dongle

Linux has no driver for the dongle. Use the open-source driver **xone**.

1. Install the kernel headers and DKMS of your Linux.
2. Get xone, and follow its install steps. It builds with DKMS.
3. Get the firmware of the dongle with the script that comes with xone. It downloads it from Microsoft.
4. Plug the dongle in.

## Pair the controller

1. Put batteries in the controller.
2. Press the pair button on the dongle. Its light blinks.
3. Press the Xbox button to switch the controller on.
4. Hold the pair button on the top of the controller until the Xbox button blinks fast.
5. Wait until the Xbox button stays on. The controller is paired.

You pair it once. Later, the Xbox button switches it on, and it connects by itself.

## Check that it works

1. Run `grep 'Microsoft Xbox Controller' /proc/bus/input/devices`. It prints one line with that name.
2. Start the drive program: `scripts/pad.py oniri`.
3. Read the controller line on the drive screen. It says `controller connected, LB up`.
4. Press LB. The button lights up on the screen as `*LB*`.

If the screen says `controller not seen: not on the laptop`, the laptop has no controller. Check the dongle, the batteries and the pairing. `pad.py` also prints why it refused a device when it starts.

## Batteries

The laptop does not notice when the controller dies. Empty batteries look like a hand that holds still. Change the batteries before they are empty. [Drive the robot](../../start-here/drive-robot/#if-the-controller-dies) says what the robot does then.
