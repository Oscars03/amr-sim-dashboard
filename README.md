# IRiSH AMR Simulator

English | [ไทย](README.th.md)

A 2D simulator for mobile robots on ROS 2, with a desktop dashboard that starts the sim, drives the robot and builds new robots and maps without typing ROS commands. It ships three robots (tango, rhino, mecanum) and two worlds (Square Room and Shape Room). The sim publishes `/odom`, `/scan`, `/imu` and `/camera/image_raw`, so your own ROS 2 nodes can use it like a real robot.

[Latest release](https://github.com/Oscars03/amr-sim-dashboard/releases/latest)

## Install

You need Ubuntu 22.04, 24.04 or 26.04 on x86_64 or arm64. On Windows or macOS, install Ubuntu in a VM (VirtualBox, VMware, UTM) with at least 4 GB RAM, 2 CPUs and 3D acceleration on.

Open a terminal and run this line, without `sudo`:

```bash
bash <(wget -qO- https://raw.githubusercontent.com/Oscars03/amr-sim-dashboard/main/install.sh)
```

The script first lists what is installed and what is missing. Then it installs what is missing by itself, in this order:

1. ROS 2 apt repository
2. ROS 2 Desktop, which includes RViz: Humble on 22.04, Jazzy on 24.04, Lyrical on 26.04. If you already have ROS 2 Desktop, this step is skipped
3. rosbridge and rosapi
4. numpy
5. libfuse2, which the AppImage needs to start
6. Electron's libraries (only the missing ones)
7. A line in `~/.bashrc`, so `ros2` works in every new terminal
8. The app, saved as `~/Applications/irish-amr-sim.AppImage`
9. A menu entry

What you already have stays. An existing ROS 2 only gets the missing packages, and the app is replaced only if a newer version is out. If you also have the app from a `.deb`, the script asks whether to remove that copy.

`sudo` asks for your password once, before the first step. You can run it again at any time, and `--check` only reports without installing anything.

To update, do nothing: the app checks for a new version each time it opens. You can also click ⟳ (Check for updates) at the top right, then Update Now, then Restart now. No password is needed.

## Use

1. Open IRiSH AMR Simulator from the menu. The Environment Check window should be all green.
2. Pick a Robot and a World, set the spawn pose if you want, and press Launch. The status goes from `LAUNCHING` to `RUNNING` and the robot appears on the map.
3. Click the map, then drive with the keyboard or the on-screen pad. The camera follows the robot: scroll to zoom, drag with the middle button to look around, and press Center to go back to the robot.

| Key | Action |
| --- | --- |
| `I` / `,` | forward / reverse |
| `J` / `L` | turn left / right |
| `U` `O` `M` `.` | diagonals |
| `K` | stop |
| `W` / `X`, `E` / `C` | faster / slower, linear and turn |
| hold `Shift` | slide sideways (mecanum and omni robots) |

`Ctrl+K` opens the command palette and `?` lists every shortcut.

You can also:

- switch from Web control to Terminal, so your own node or `teleop_twist_keyboard` publishes `/cmd_vel` instead;
- watch topics and services in the Topic Monitor;
- create a robot from a form (diff drive, Ackermann, mecanum or omni), and the app writes the URDF;
- draw a world, or import a ROS map (`.pgm` + `.yaml` from `map_saver`).

Press Stop when you are done. If the robot does not move for an hour, the sim stops itself.

## ROS 2 topics

While the sim is `RUNNING`, any ROS 2 node on the same machine can use these topics. Open a terminal and try `ros2 topic echo /odom`.

| Topic | Type | Direction |
| --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/Twist` | to the sim: drives the robot |
| `/odom` | `nav_msgs/Odometry` | from the sim: wheel odometry |
| `/ground_truth/odom` | `nav_msgs/Odometry` | from the sim: true pose |
| `/scan` | `sensor_msgs/LaserScan` | from the sim |
| `/imu` | `sensor_msgs/Imu` | from the sim |
| `/joint_states` | `sensor_msgs/JointState` | from the sim |
| `/camera/image_raw` | `sensor_msgs/Image` | from the sim |
| `/collision` | `std_msgs/Bool` | from the sim |
| `/reset_pose` (service) | `std_srvs/Trigger` | to the sim: puts the robot back at its spawn pose |

`/initialpose` (2D Pose Estimate in RViz) does not move the robot. As on a real robot, it is only for your localization node, such as AMCL.

To drive from your own node, press Terminal in the app first, so the app stops publishing `/cmd_vel`. The robot keeps following the last command until it gets a new one. Turn on the watchdog in the app to make it stop 0.5 s after the commands stop. If you started the app with a `ROS_DOMAIN_ID`, use the same number in the terminal.

## Troubleshooting

Run `install.sh --check` first: it lists anything missing.

| Problem | Fix |
| --- | --- |
| The AppImage does not open, or shows `error loading libfuse.so.2` | Run `install.sh`, or `sudo apt install libfuse2t64` (`libfuse2` on 22.04). |
| Environment Check shows red items | Run `install.sh`. It installs only what is missing. |
| Launch hangs or says a port is in use | Something else holds port 3001 or 9090. Find it with `ss -ltnp \| grep -E ':(3001\|9090) '`, close it and reopen the app. |
| Black or laggy window in a VM | Turn on 3D acceleration, or start the app with `LIBGL_ALWAYS_SOFTWARE=1 ~/Applications/irish-amr-sim.AppImage --disable-gpu`. |
| In class, your robot moves when someone else drives | VMs on a bridged network share ROS 2 traffic. Use NAT, or give each student a different number from 0 to 101: `ROS_DOMAIN_ID=17 ~/Applications/irish-amr-sim.AppImage` ([ROS 2 docs](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Intermediate/About-Domain-ID.rst)). |
| An update fails | The AppImage must be in a folder you can write to, such as `~/Applications`. |
| `ros2: command not found` in a terminal | Open a new terminal, or run `source /opt/ros/<distro>/setup.bash` in this one. |

## Test results (v0.5.1)

| Test | Result |
| --- | --- |
| Sim unit tests (pytest) | 147/147 |
| Dashboard unit tests (vitest) and lint | 117/117 |
| Drive every robot in every world | 6/6 |
| Every topic above, in and out, on all 3 robots | works |
| `install.sh` on clean Ubuntu 22.04, 24.04, 26.04 × amd64, arm64 ([CI](.github/workflows/install-smoke.yml)) | 6/6 |
| Release packages on clean ROS 2 Humble, Jazzy, Lyrical × amd64, arm64 ([CI](.github/workflows/release-smoke.yml)) | 6/6 |
| Update from inside the app (AppImage) | works |
| Software rendering, no GPU | works |

![CPU use of the sim per robot](docs/sim-cpu.svg)

| Robot | Lidar | CPU, room | CPU, office | Sim node RAM |
| --- | --- | --- | --- | --- |
| tango | 500 rays, 12 m | 21.1% | 21.6% | 77 MB |
| rhino | 3240 rays, 30 m | 25.2% | 24.5% | 77 to 79 MB |
| mecanum | 3240 rays, 30 m | 23.8% | 23.6% | 77 to 78 MB |

Every robot publishes `/odom` at 20 Hz, and `/scan` and `/camera/image_raw` at 10 Hz. CPU and RAM were measured on v0.5.0; the sim code is the same. The whole sim stack uses about 313 MB of RAM, not counting the app window. The first launch takes about 4.6 s to the first `/odom`, later ones 2.5 to 3.0 s.

Measured on an i7-11800H with Ubuntu 24.04 and ROS 2 Jazzy, driving in a circle (0.2 m/s, 0.3 rad/s) for 30 s, mean of 2 runs. 100% is one CPU core. A VM will give different numbers.

## Compared with other simulators

From each project's documentation, read on 2026-12-12; we have not benchmarked them side by side.

| | IRiSH AMR Sim | Stage ([stage_ros2](https://github.com/tuw-robotics/stage_ros2)) | Flatland ([ros2 branch](https://github.com/avidbots/flatland/tree/ros2)) | turtlesim | Gazebo Harmonic |
| --- | --- | --- | --- | --- | --- |
| Dimensions | 2D | 2.5D | 2.5D | 2D | 3D |
| Install | one script, prebuilt app | build from source | build from source | apt | apt ([docs](https://gazebosim.org/docs/latest/ros_installation/)) |
| 2D lidar | ✅ per robot, set in the URDF | ✅ | ✅ | ❌ | ✅ ([sensors](https://gazebosim.org/docs/harmonic/sensors/)) |
| Drive models | diff drive, Ackermann, mecanum, omni | Twist, Ackermann | diff drive, tricycle ([docs](https://flatland-simulator.readthedocs.io/)) | Twist | diff drive, Ackermann, mecanum ([systems](https://gazebosim.org/api/sim/8/namespacegz_1_1sim_1_1systems.html)) |
| Maps | JSON, ROS map import, in-app editor | world files | YAML + map image | none | SDF |
| UI | dashboard: launch, teleop, robot and world editors | RViz | flatland_viz or RViz | Qt window | Gazebo GUI |
| Several robots at once | ❌ | ✅ | via a spawn service | ✅ | not stated |
