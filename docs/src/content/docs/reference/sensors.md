---
title: Sensors
description: "What Onirik V0 sees with today: a depth camera with video, a 360° lidar, and the encoders of its wheels. What each one gives, and how often."
---

Onirik V0 has three kinds of sensors: a depth camera, a lidar and the encoders in its wheels. The numbers below are the settings of the robot today.

## Depth camera

A Luxonis OAK 4 D Pro with a wide lens. It sits on the camera shelf at the front, and looks ahead. It gets its data and its power over one Ethernet cable, from a port with PoE+ of the network switch.

| What it gives | How often |
|---|---|
| Video of both eyes, H.264, 320 x 200 pixels | 30 times a second |
| A depth map, 640 x 400 pixels, in mm | Up to 30 times a second |
| Objects in the picture: an outline, a name and a distance for each | Up to 30 times a second |
| Motion: its IMU | 200 times a second |

- The depth map follows one eye of the camera.
- Infrared dots help the depth in the dark. Without them, a dark room gives almost no depth.
- A small model runs on the camera itself and finds the objects. It is RF-DETR, in its smallest size.
- These rates need a gigabit link between the camera and the computer. Over 100 Mbit/s the depth rate must be set lower.

## Lidar

A Slamtec RPLIDAR C1. It turns all the way round and measures the distance in one flat plane.

| What it gives | How often |
|---|---|
| One scan of 360°, in 720 steps | About 10 times a second |

- It sees only its own plane. Anything lower or higher, such as a pallet on the floor or a table top, it does not see.
- It connects to the computer over USB, through its own small board.

## Wheel encoders

Each drive wheel has sensors in its motor. Its motor driver reads them, and the computer gets the turns of each wheel over the CAN bus. From them it works out how far the robot has moved and turned.

| What it gives | How often |
|---|---|
| Position and speed of each wheel | 50 times a second, as topics |
| The way the robot has moved, from both wheels | 50 times a second |

Wheels slip, so this drifts over time. It is good for short moves.
