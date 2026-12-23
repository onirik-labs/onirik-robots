---
title: What the robot is today
description: What Onirik V0 does today, what it does not do yet, and where to read on.
---

Onirik V0 is a robot base with two wheels. One robot is built, and it drives on the floor.

## What it does

- **It drives by hand.** A person drives it with a game controller, or with the Teleop panel of Foxglove. It moves only while the person holds a button. [Drive the robot](../drive-robot/) has the controls and the rules.
- **It sees with a depth camera.** The camera gives video, a depth map and its motion.
- **It finds objects.** A small model, RF-DETR, runs on the camera. It names each object it finds, and gives its outline. The program measures its distance from the depth map.
- **It sees around itself with a lidar.** The lidar measures the distance all the way round, in one flat plane.
- **It counts the turns of its wheels.** From them it works out how far it has moved.
- **It shows all of this live.** You see the robot, the camera, the objects and the lidar in Foxglove, while it drives.
- **It speaks ROS 2.** It publishes its position, its wheels and its lidar as ROS 2 topics. The topic names can still change.

[Sensors](../../reference/sensors/) gives the numbers of each sensor.

## What it does not do yet

- **It does not stop for people or obstacles.** The camera and the lidar only show what they see. The person who drives has to stop.
- It does not make a map.
- It does not drive by itself. A person drives every move.

## Know the limits

Onirik V0 is a prototype for developers and labs. It has no safety certification.

- **It has no brake.** When the motors are off, the wheels roll on.
- **It has no wireless stop.** The AC button of the Anker, on the robot, is the only stop that cuts the power of the motors.
- **Two people at every drive.** One drives. The other stays beside the robot with a hand at the AC button.

The [floor rule](../../operate/floor-rule/) has every rule for a drive.

[What comes next](../../roadmap/) lists the next steps.

## Where to start

- **Build your own:** [Build Onirik V0](../build-robot/) leads through the build, from the frame to the first drive. Driving needs the robot software, which is not public yet: see [What is open](../../explanation/open-and-closed/).
- **Drive it:** [Drive the robot](../drive-robot/).
- **Change the design on your computer:** [Try a change](../../simulation/try-a-change/).
- **See what is open:** [What is open and what is not](../../explanation/open-and-closed/).
