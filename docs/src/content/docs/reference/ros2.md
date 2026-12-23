---
title: ROS 2
draft: true # not in the build: the topic names can still change, and nobody has tested them with a real ROS 2 install
description: The ROS 2 topics of Onirik V0, with their message types and rates. Not tested yet with a real ROS 2 install.
---

The program on the robot speaks ROS 2 Jazzy over [rmw_zenoh](https://github.com/ros2/rmw_zenoh). The robot itself has no ROS 2 install.

:::note
Not tested yet with a real ROS 2 install. We checked the topics on the robot with a zenoh client that reads and writes the same messages.
:::

## Connect

- Set `RMW_IMPLEMENTATION=rmw_zenoh_cpp`. The domain is 0.
- The program on the robot is the zenoh router. It listens on port 7447 of the robot, only on the robot itself. Do not start `rmw_zenohd` on the robot: ROS 2 then stays off.
- From another computer, forward port 7447 of the robot to your computer, for example with an SSH tunnel.

## Topics

| Topic | Direction | Type | Rate |
|---|---|---|---|
| `/oniri/odom` | out | `nav_msgs/msg/Odometry` | 50 Hz |
| `/oniri/wheel_joints` | out | `sensor_msgs/msg/JointState` | 50 Hz |
| `/oniri/armed` | out | `std_msgs/msg/Bool` | 50 Hz |
| `/tf` | out | `tf2_msgs/msg/TFMessage` | 50 Hz |
| `/tf_static` | out | `tf2_msgs/msg/TFMessage` | 1 Hz |
| `/robot_description` | out | `std_msgs/msg/String` | 1 Hz |
| `/oniri/scan` | out | `sensor_msgs/msg/LaserScan` | 10 Hz |
| `/oniri/camera/left/camera_info` | out | `sensor_msgs/msg/CameraInfo` | 1 Hz |
| `/oniri/camera/right/camera_info` | out | `sensor_msgs/msg/CameraInfo` | 1 Hz |
| `/oniri/camera/depth/camera_info` | out | `sensor_msgs/msg/CameraInfo` | 1 Hz |
| `/oniri/cmd_vel` | in, off by default | `geometry_msgs/msg/Twist` | 5 Hz or more |

- `/oniri/odom` is the odometry of both wheels, from `odom` to `base_link`. It starts at 0 each time the program starts.
- `/oniri/scan` is one turn of the lidar, in the frame `laser`: 720 distances, in steps of 0.5°.
- `/robot_description` is the URDF of the robot. `/tf_static` places the lidar, the camera and the casters on it.
- The camera infos are sent only when the camera has a usable calibration. The camera pictures and the objects it finds are not ROS 2 topics. You see them in Foxglove.

## Quality of service

Every topic uses the `sensor_data` profile: best effort, volatile, the last 5 messages. Nothing is latched. That is why `/tf_static` and `/robot_description` repeat once a second. Subscribe with a best-effort profile, for example:

```sh
ros2 topic echo --qos-profile sensor_data /oniri/odom
```

## Drive with `/oniri/cmd_vel`

- **It is off by default.** The robot does not listen to this topic until the person who runs it sets `ros2_cmd_vel` to `true` in `oniri.ron` and installs the app again.
- Only `linear.x` (m/s, forwards) and `angular.z` (rad/s, to the left) count.
- ROS 2 cannot arm the robot. Only a person arms it. While it is disarmed, `cmd_vel` moves nothing.
- Send 5 messages a second or more. After 200 ms without a message, the wheels slow down to a stop.
- A command from ROS 2 is held to 0.113 m/s, whatever speed limit a person has set.
- A person comes first. After a command from a person, `cmd_vel` waits until the wheels stand still.
