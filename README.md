# IRiSH AMR Simulator

<img src="src/assets/logo.svg" width="96" align="right" alt="">

English | [ไทย](README.th.md)

A 2D simulator for mobile robots on ROS 2. Its desktop app starts the sim, drives the robot and lets you build new robots and worlds without typing ROS commands. It comes with three robots (tango, rhino, mecanum) and two worlds (Square Room and Shape Room). The sim publishes `/odom`, `/scan`, `/imu` and `/camera/image_raw`, so your own ROS 2 nodes can use it like a real robot.

[Latest release](https://github.com/Oscars03/amr-sim-dashboard/releases/latest). The file names say `jazzy`, but the same files also run on Humble and Lyrical.

## Install

You need Ubuntu 22.04, 24.04 or 26.04 on x86_64 or arm64. On Windows or macOS, install Ubuntu in a VM (VirtualBox, VMware, UTM) with at least 4 GB RAM, 2 CPUs and 3D acceleration on.

Open a terminal and run this line, without `sudo`:

```bash
bash <(wget -qO- https://raw.githubusercontent.com/Oscars03/amr-sim-dashboard/main/install.sh)
```

The script lists what your computer has and what is missing, then installs the missing parts:

- ROS 2 Desktop from the ROS 2 apt repository, with RViz: Humble on 22.04, Jazzy on 24.04, Lyrical on 26.04
- rosbridge, rosapi, numpy, libfuse2 and the libraries the app window needs
- the app, saved as `~/Applications/irish-amr-sim.AppImage`, and its entry in the app menu
- one line at the end of `~/.bashrc`, so `ros2` works in every new terminal. If the file already loads ROS 2 or a ROS 2 workspace, it is not changed

An existing ROS 2 stays. The app is replaced only if a newer version is out. On Ubuntu 22.04, the script also updates systemd and udev before it installs ROS 2, as the ROS 2 docs ask. If you also have the app from a `.deb`, the script asks whether to remove that copy.

`sudo` asks for your password once, before the first step. You can run the same line again at any time. To see what is missing without installing anything, add `--check` at the end:

```bash
bash <(wget -qO- https://raw.githubusercontent.com/Oscars03/amr-sim-dashboard/main/install.sh) --check
```

The app looks for a new version each time it opens. If there is one, a window opens: press Update Now, then Restart now. To look for one at any time, click ⟳ (Check for updates) at the top right. The app from this script updates without a password.

## Use

1. Open IRiSH AMR Simulator from the menu. The sim starts by itself with tango in Square Room. If it does not start, click the ROS2 status at the bottom left, then Open Environment Check, to see what is missing.
2. Drive with the keyboard, or with the pad in the Drive tab. The keys need an English keyboard layout, and they are off while a text box or list is selected: click the map to drive again. The view follows the robot: scroll to zoom, drag with the left button to rotate, drag with the middle button to move the view, and press Center to go back to the robot.
3. To use another robot or world, open the Setup tab (gear icon), pick a Robot and a World, set the Spawn Pose (start position) if you want, and press Launch. When the status says `RUNNING`, the sim is ready.

| Key | Action |
| --- | --- |
| `I` / `,` | forward / reverse |
| `J` / `L` | turn left / right on the spot. rhino steers like a car, so only its front wheels turn: use the next row instead |
| `U` `O` `M` `.` | drive and turn at the same time: forward left, forward right, reverse left, reverse right |
| `K` | stop |
| `W` / `X` | drive faster / slower |
| `E` / `C` | turn faster / slower |
| `Q` / `Z` | both faster / both slower |
| `Shift` + `J` / `L` | slide left / right, mecanum and omni robots only. `Shift` + `U` `O` `M` `.` slides diagonally |

After you let go of a key, the robot keeps moving until you press `K`. Turn WATCHDOG on in the Drive tab to make it stop when you let go. `Ctrl+K` opens a list of commands you can search, and `?` shows the keyboard shortcuts.

You can also:

- switch from UI to Terminal in the Drive tab, so your own node or `teleop_twist_keyboard` publishes `/cmd_vel` instead;
- read the messages on any topic in the Topic Monitor (Console tab, the `>_` icon);
- click Create Robot (robot icon) at the top right and fill in a form (diff drive, Ackermann, mecanum or omni). The app writes the URDF, the file that describes the robot;
- click Create World (globe icon) at the top right to draw a world, or to import a ROS map (`.pgm` + `.yaml` from `map_saver`).

Back, at the top left, takes you from those two pages to the simulator.

You can make the window as small as 360 x 360. When it is narrower than 1000, the map fills it: click a tab icon to slide that panel in, and click the map to close it. The drive keys work either way.

Press Stop in the Setup tab when you are done. If the robot does not move for an hour, the sim stops itself.

## ROS 2 topics

While the sim is running, any ROS 2 node on the same machine can use these topics. Open a terminal and try `ros2 topic echo /odom`.

Your node sends:

| Topic | Type | What it does |
| --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/Twist` | drives the robot |
| `/steering_cmd` | `std_msgs/Float64` | steers the front wheels: 1 is full left, -1 is full right. Keep sending it, each value counts for 0.5 s (Ackermann robots only) |
| `/camera/shutter` | `std_msgs/Empty` | asks for one extra camera image |

The sim sends:

| Topic | Type | What it carries |
| --- | --- | --- |
| `/odom` | `nav_msgs/Odometry` | position from the wheels. With the robots in the app it has no error, so it equals `/ground_truth/odom` |
| `/ground_truth/odom` | `nav_msgs/Odometry` | true position |
| `/tf` | `tf2_msgs/TFMessage` | `odom` to `base_link` |
| `/tf_static` | `tf2_msgs/TFMessage` | where the lidar sits on the robot, and `base_footprint`, the same point as `base_link` |
| `/robot_description` | `std_msgs/String` | the URDF, so RViz can draw the robot |
| `/scan` | `sensor_msgs/LaserScan` | lidar |
| `/imu` | `sensor_msgs/Imu` | true heading, and the turn rate you commanded. No noise |
| `/wheel/encoder` | `std_msgs/String` | `ENC:` and the running tick count of each wheel: left, right. Mecanum: front left, front right, rear left, rear right. Omni: 3 or 4 wheels, counter-clockwise from the front |
| `/wheel/vel` | `geometry_msgs/Twist` | speed worked out from the wheels |
| `/joint_states` | `sensor_msgs/JointState` | front wheel angle (Ackermann robots only, empty for the others) |
| `/camera/image_raw` | `sensor_msgs/Image` | camera image |
| `/collision` | `std_msgs/Bool` | `true` while a wall blocks the robot |
| `/effect_active` | `std_msgs/Bool` | `true` for 3 s after the effect starts, then `false` |

Services, both `std_srvs/Trigger`: `/actuate_effect` starts the effect, a 3 s firing animation on the robot, like ACTUATE EFFECT in the Drive tab, and `/reset_pose` puts the robot back at its spawn pose.

`/initialpose` (2D Pose Estimate in RViz) does not move the robot. As on a real robot, it is only for your localization node, such as AMCL.

To drive from your own node, first switch to Terminal in the Drive tab, so the app stops publishing `/cmd_vel`. The robot keeps following the last command until it gets a new one. With WATCHDOG on, it stops 0.5 s after the commands stop. If you started the app with a `ROS_DOMAIN_ID`, set the same number in the terminal first, for example `export ROS_DOMAIN_ID=17`.

## Mapping and navigation

The sim works with slam_toolbox and Nav2. Install them once:

```bash
sudo apt install ros-$ROS_DISTRO-slam-toolbox ros-$ROS_DISTRO-navigation2 ros-$ROS_DISTRO-nav2-bringup
```

Press Launch in the app first and leave it running. Run each command below in its own terminal.

### Make a map

```bash
ros2 launch slam_toolbox online_async_launch.py use_sim_time:=false
```

```bash
ros2 launch nav2_bringup rviz_launch.py
```

Drive around in the app until the whole room shows in RViz, then save the map as `~/room.yaml`:

```bash
ros2 run nav2_map_server map_saver_cli -f ~/room --ros-args -p save_map_timeout:=10.0
```

### Drive to a goal

Stop slam_toolbox with `Ctrl+C`, keep RViz open, and start Nav2 with your map:

```bash
ros2 launch nav2_bringup bringup_launch.py map:=$HOME/room.yaml
```

In RViz, click 2D Pose Estimate and drag an arrow from where the robot is, in the direction it faces. Then click Nav2 Goal and do the same where it should go.

Nav2's default settings work for tango and mecanum. rhino steers like a car and needs its own Nav2 settings.

On Ubuntu 26.04 (Lyrical), Nav2 sends `/cmd_vel` as `TwistStamped`, but the sim reads `Twist`. Make this settings file once, and add `params_file:=$HOME/nav2.yaml` to the Nav2 command:

```bash
{ cat /opt/ros/lyrical/share/nav2_bringup/params/nav2_params.yaml; printf '\n/**:\n  ros__parameters:\n    enable_stamped_cmd_vel: false\n'; } > ~/nav2.yaml
```

### With the tango_controller package

Use its own launch files in place of the slam_toolbox and Nav2 commands above. The second one opens RViz too.

```bash
ros2 launch tango_controller mapping.launch.py
```

```bash
ros2 launch tango_controller navigation.launch.py map:=$HOME/room.yaml
```

Do not run `tango_bringup.launch.py` with the sim. It drives the real robot, and its `/odom` would clash with the sim's.

## Troubleshooting

Run the install line with `--check` first. It lists what is missing.

| Problem | Fix |
| --- | --- |
| The AppImage does not open, or shows `error loading libfuse.so.2` | Run the [install line](#install) again, or `sudo apt install libfuse2t64` (`libfuse2` on 22.04). |
| Environment Check shows red items | Run the [install line](#install) again, then close the app and open it again. |
| The app says port 3001 or 9090 is used | Close the app, find the program that holds the port with `ss -ltnp \| grep -E ':(3001\|9090) '`, close it and open the app again. |
| The app says the simulation stopped with an error, or that there is no robot data | After an error, the Setup tab shows the last lines from ROS 2. Press Stop, then Launch. If it happens again, start the app with `~/Applications/irish-amr-sim.AppImage 2>&1 \| tee ~/amr.log` and send `amr.log` in an [issue](https://github.com/Oscars03/amr-sim-dashboard/issues). |
| Black or laggy window in a VM | Turn on 3D acceleration, or start the app with `LIBGL_ALWAYS_SOFTWARE=1 ~/Applications/irish-amr-sim.AppImage --disable-gpu`. |
| On Ubuntu 22.04, your robot moves when a classmate drives | Computers on the same network share ROS 2 traffic, and so do VMs on a bridged network. Give each student a different number from 0 to 101: `ROS_DOMAIN_ID=17 ~/Applications/irish-amr-sim.AppImage` ([ROS 2 docs](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Intermediate/About-Domain-ID.rst)). |
| On Ubuntu 24.04 or 26.04, another computer does not see the robot | The app keeps ROS 2 traffic on your computer. To share it, start the app with `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET ~/Applications/irish-amr-sim.AppImage`. |
| An update fails | The AppImage must be in a folder you can write to, such as `~/Applications`. |
| `ros2: command not found` in a terminal | Open a new terminal, or run `source /opt/ros/jazzy/setup.bash` in this one (`humble` on 22.04, `lyrical` on 26.04). |

## Test results

| Test | Result |
| --- | --- |
| Sim unit tests (pytest) | 164/164 |
| App unit tests (vitest) and lint | 124/124 |
| Drive every robot in every world | 6/6 |
| `install.sh` on clean Ubuntu 22.04, 24.04, 26.04 × amd64, arm64 ([CI](.github/workflows/install-smoke.yml)) | 6/6 |
| Release `.deb` on clean ROS 2 Humble, Jazzy, Lyrical × amd64, arm64 ([CI](.github/workflows/release-smoke.yml)) | 6/6 |
| Sim on a computer with wrong settings (pip, conda, RMW, `ROS_DOMAIN_ID`, port 9090), same six systems: it starts or names the problem ([CI](.github/workflows/launch-check.yml)) | 6/6 |
| Update from inside the app (AppImage) | works |
| Software rendering, no GPU | works |

![CPU use of the sim per robot](docs/sim-cpu.svg)

| Robot | Lidar | CPU of the whole sim, Square Room | CPU of the whole sim, Shape Room | RAM of the sim node |
| --- | --- | --- | --- | --- |
| tango | 500 rays, 12 m | 21.1% | 21.6% | 77 MB |
| rhino | 3240 rays, 30 m | 25.2% | 24.5% | 77 to 79 MB |
| mecanum | 3240 rays, 30 m | 23.8% | 23.6% | 77 to 78 MB |

Every robot publishes `/odom` at 20 Hz, and `/scan` and `/camera/image_raw` at 10 Hz. The whole sim uses about 313 MB of RAM, not counting the app window. After you press Launch, the first `/odom` arrives in about 4.6 s the first time and in 2.5 to 3.0 s after that.

Measured with v0.5.0 on an i7-11800H, Ubuntu 24.04 and ROS 2 Jazzy. Each robot was told to drive in a circle (0.2 m/s, 0.3 rad/s) for 30 s; rhino drove a wider one because its steering is limited. Mean of 2 runs, 100% is one CPU core. A VM will give different numbers.

## Compared with other simulators

From each project's documentation, read on 2026-12-12. We have not benchmarked them side by side.

| | IRiSH AMR Sim | Stage ([stage_ros2](https://github.com/tuw-robotics/stage_ros2)) | Flatland ([ros2 branch](https://github.com/avidbots/flatland/tree/ros2)) | turtlesim | Gazebo Harmonic |
| --- | --- | --- | --- | --- | --- |
| Dimensions | 2D | 2.5D | 2.5D | 2D | 3D |
| Install | one script, prebuilt app | build from source | build from source | apt | apt ([docs](https://gazebosim.org/docs/latest/ros_installation/)) |
| 2D lidar | ✅ per robot, set in the URDF | ✅ | ✅ | ❌ | ✅ ([sensors](https://gazebosim.org/docs/harmonic/sensors/)) |
| Drive models | diff drive, Ackermann, mecanum, omni | diff drive, omni, car ([source](https://github.com/tuw-robotics/Stage/blob/master/libstage/model_position.cc)) | diff drive, tricycle ([docs](https://flatland-simulator.readthedocs.io/)) | none, the turtle follows `/turtle1/cmd_vel` | diff drive, Ackermann, mecanum ([systems](https://gazebosim.org/api/sim/8/namespacegz_1_1sim_1_1systems.html)) |
| World format | JSON, drawn in the app or imported from a ROS map | world files | YAML + map image | none | SDF |
| UI | desktop app: launch, drive, build robots and worlds | Stage window, RViz | flatland_viz or RViz | Qt window | Gazebo GUI |
| Several robots at once | ❌ | ✅ | ✅ ([docs](https://flatland-simulator.readthedocs.io/en/latest/core_functions/world.html)) | ✅ | ✅ ([docs](https://gazebosim.org/docs/harmonic/spawn_urdf/)) |

Developed at IRiSH (Intelligent Robot and Industrial System Hub).
