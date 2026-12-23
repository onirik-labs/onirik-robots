---
title: Architecture
description: One program on the robot runs the wheels, the camera, the lidar and the live view.
---

One program runs on the computer of the robot. It runs every part of the robot together:

- **The wheels.** It talks to both motor drivers over the CAN bus. It sends the speed of each wheel, and reads its turns back.
- **The camera.** It reads the video, the depth map, the motion and the objects that the camera finds.
- **The lidar.** It reads one scan of 360° about ten times a second.
- **The live view.** It sends all of this to Foxglove, where you see it while the robot drives.
- **ROS 2.** It publishes the position, the wheels, the lidar and the camera calibration as ROS 2 topics. The pictures stay in Foxglove. The topic names can still change.

The program is written in Rust. It runs on [Copper](https://github.com/copper-project/copper-rs), a runtime for robots. Each part is a task of its own. A camera or a lidar that is missing does not stop the wheels.

## One way to the wheels

Every command to move goes through one safety gate: from the controller, from Foxglove, and from ROS 2 when it is switched on. The gate does these things:

- It starts **disarmed**. Only a person arms it.
- It keeps every command under the speed limit that a person has set.
- It slows the wheels to a stop when the commands stop.

[Drive the robot](../../start-here/drive-robot/) says how this feels when you drive.
