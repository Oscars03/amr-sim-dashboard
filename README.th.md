# IRiSH AMR Simulator

<img src="src/assets/logo.svg" width="96" align="right" alt="">

[English](README.md) | ไทย

simulator หุ่นยนต์เคลื่อนที่แบบ 2D บน ROS 2 มีแอปสำหรับเปิด sim ขับหุ่น และสร้างหุ่นหรือ world (ห้องที่หุ่นวิ่ง) ใหม่ได้โดยไม่ต้องพิมพ์คำสั่ง ROS มีหุ่นมาให้ 3 ตัว (tango, rhino, mecanum) และ world 2 แบบ (Square Room และ Shape Room) sim publish `/odom`, `/scan`, `/imu` และ `/camera/image_raw` node ROS 2 ที่เขียนเองจึงใช้ sim แทนหุ่นจริงได้

[ดาวน์โหลดเวอร์ชันล่าสุด](https://github.com/Oscars03/amr-sim-dashboard/releases/latest) ชื่อไฟล์เขียนว่า `jazzy` แต่ไฟล์เดียวกันใช้กับ Humble และ Lyrical ได้ด้วย

## ติดตั้ง

ใช้ได้กับ Ubuntu 22.04, 24.04 หรือ 26.04 ทั้ง x86_64 และ arm64 ถ้าใช้ Windows หรือ macOS ให้ลง Ubuntu ใน VM (VirtualBox, VMware, UTM) ให้ RAM อย่างน้อย 4 GB, 2 CPU และเปิด 3D acceleration

เปิด terminal แล้วรันบรรทัดนี้ โดยไม่ต้องใส่ `sudo`:

```bash
bash <(wget -qO- https://raw.githubusercontent.com/Oscars03/amr-sim-dashboard/main/install.sh)
```

สคริปต์จะแสดงว่าเครื่องมีอะไรแล้วและขาดอะไร แล้วลงส่วนที่ขาดให้:

- ROS 2 Desktop จาก ROS 2 apt repository มี RViz มาด้วย: Humble บน 22.04, Jazzy บน 24.04, Lyrical บน 26.04
- rosbridge, rosapi, numpy, libfuse2 และไลบรารีที่หน้าต่างแอปต้องใช้
- ตัวแอป เก็บไว้ที่ `~/Applications/irish-amr-sim.AppImage` และชื่อแอปในเมนูของ Ubuntu
- 1 บรรทัดท้ายไฟล์ `~/.bashrc` ให้พิมพ์ `ros2` ได้ในทุก terminal ที่เปิดใหม่ ถ้าไฟล์นี้โหลด ROS 2 หรือ workspace ของ ROS 2 อยู่แล้ว จะไม่แก้

ROS 2 ที่มีอยู่แล้วจะไม่หาย ตัวแอปจะโหลดใหม่ก็ต่อเมื่อมีเวอร์ชันใหม่กว่า บน Ubuntu 22.04 สคริปต์จะอัปเดต systemd และ udev ก่อนลง ROS 2 ตามที่เอกสาร ROS 2 แนะนำ ถ้าเคยลงแอปจาก `.deb` ไว้ด้วย สคริปต์จะถามว่าจะลบตัวนั้นไหม

`sudo` จะขอรหัสผ่านครั้งเดียวก่อนเริ่มขั้นแรก รันบรรทัดเดิมซ้ำเมื่อไรก็ได้ ถ้าแค่อยากดูว่าขาดอะไรโดยไม่ลงอะไร ให้เติม `--check` ต่อท้าย:

```bash
bash <(wget -qO- https://raw.githubusercontent.com/Oscars03/amr-sim-dashboard/main/install.sh) --check
```

แอปจะเช็คเวอร์ชันใหม่ทุกครั้งที่เปิด ถ้ามีจะมีหน้าต่างขึ้นมา ให้กด Update Now แล้วกด Restart now ถ้าอยากเช็คเองให้กด ⟳ (Check for updates) ที่มุมขวาบน แอปที่ลงด้วยสคริปต์นี้อัปเดตได้โดยไม่ต้องใส่รหัสผ่าน

## ใช้งาน

1. เปิด IRiSH AMR Simulator จากเมนู sim จะเริ่มเองด้วยหุ่น tango ใน Square Room ถ้าไม่เริ่ม ให้กดสถานะ ROS2 ที่มุมซ้ายล่าง แล้วกด Open Environment Check เพื่อดูว่าขาดอะไร
2. ขับด้วยคีย์บอร์ดหรือปุ่มในแท็บ Drive ต้องสลับแป้นพิมพ์เป็นภาษาอังกฤษก่อน และถ้าช่องกรอกหรือรายการยังถูกเลือกอยู่ ปุ่มขับจะไม่ทำงาน ให้คลิกที่แผนที่แล้วขับต่อได้เลย ภาพจะเลื่อนตามหุ่นไปเอง หมุนล้อเมาส์เพื่อซูม ลากด้วยปุ่มซ้ายเพื่อหมุนภาพ ลากด้วยปุ่มกลางเพื่อเลื่อนภาพ และกด Center เพื่อกลับมาที่หุ่น
3. ถ้าจะเปลี่ยนหุ่นหรือ world ให้เปิดแท็บ Setup (รูปเฟือง) เลือก Robot และ World ตั้ง Spawn Pose (ตำแหน่งเริ่มต้น) ถ้าต้องการ แล้วกด Launch พอสถานะขึ้น `RUNNING` ก็ใช้ได้

| ปุ่ม | ทำอะไร |
| --- | --- |
| `I` / `,` | เดินหน้า / ถอย |
| `J` / `L` | หมุนซ้าย / ขวาอยู่กับที่ ส่วน rhino เลี้ยวแบบรถยนต์ กดแล้วหักแค่ล้อหน้า ให้ใช้ปุ่มแถวถัดไปแทน |
| `U` `O` `M` `.` | วิ่งพร้อมเลี้ยว: หน้าซ้าย หน้าขวา ถอยซ้าย ถอยขวา |
| `K` | หยุด |
| `W` / `X` | วิ่งเร็วขึ้น / ช้าลง |
| `E` / `C` | เลี้ยวเร็วขึ้น / ช้าลง |
| `Q` / `Z` | เร็วขึ้นทั้งคู่ / ช้าลงทั้งคู่ |
| `Shift` + `J` / `L` | สไลด์ซ้าย / ขวา เฉพาะหุ่น mecanum และ omni ส่วน `Shift` + `U` `O` `M` `.` สไลด์เฉียง |

ปล่อยปุ่มแล้วหุ่นจะยังวิ่งต่อจนกว่าจะกด `K` ถ้าอยากให้หยุดเมื่อปล่อยปุ่ม ให้เปิด WATCHDOG ในแท็บ Drive ปุ่ม `Ctrl+K` เปิดรายการคำสั่งที่พิมพ์ค้นหาได้ และ `?` แสดงปุ่มลัด

ทำอย่างอื่นได้อีก:

- สลับจาก UI เป็น Terminal ในแท็บ Drive ให้ node ของตัวเองหรือ `teleop_twist_keyboard` เป็นตัว publish `/cmd_vel` แทน
- ดูข้อความของ topic ไหนก็ได้ใน Topic Monitor (แท็บ Console รูป `>_`)
- กด Create Robot (รูปหุ่นยนต์) ที่มุมขวาบน แล้วกรอกฟอร์ม (diff drive, Ackermann, mecanum หรือ omni) แอปจะเขียน URDF ซึ่งเป็นไฟล์ที่บอกรูปร่างหุ่นให้
- กด Create World (รูปลูกโลก) ที่มุมขวาบน เพื่อวาด world เอง หรือ import แผนที่ ROS (`.pgm` + `.yaml` จาก `map_saver`)

ปุ่ม Back ที่มุมซ้ายบนจะพาจากสองหน้านี้กลับไปที่ simulator

ย่อหน้าต่างได้เล็กสุด 360 x 360 ถ้ากว้างไม่ถึง 1000 แผนที่จะเต็มหน้าต่าง กดไอคอนแท็บเพื่อเลื่อนแผงออกมา และคลิกที่แผนที่เพื่อปิด ปุ่มขับใช้ได้ทั้งตอนเปิดและปิดแผง

ใช้เสร็จแล้วกด Stop ในแท็บ Setup ถ้าหุ่นไม่ขยับนาน 1 ชั่วโมง sim จะหยุดเอง

## ROS 2 topic

ตอน sim ทำงานอยู่ node ROS 2 ตัวไหนในเครื่องเดียวกันก็ใช้ topic เหล่านี้ได้ ลองเปิด terminal แล้วรัน `ros2 topic echo /odom`

node ของเราส่งเข้า sim:

| Topic | Type | ทำอะไร |
| --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/Twist` | ขับหุ่น |
| `/steering_cmd` | `std_msgs/Float64` | หักล้อหน้า 1 คือซ้ายสุด -1 คือขวาสุด ต้องส่งซ้ำเรื่อย ๆ เพราะแต่ละค่ามีผล 0.5 วินาที (เฉพาะหุ่น Ackermann) |
| `/camera/shutter` | `std_msgs/Empty` | ขอภาพจากกล้องเพิ่ม 1 ภาพ |

sim ส่งออกมา:

| Topic | Type | ข้อมูล |
| --- | --- | --- |
| `/odom` | `nav_msgs/Odometry` | ตำแหน่งที่คิดจากล้อ หุ่นที่มากับแอปไม่มี error ค่าจึงเท่ากับ `/ground_truth/odom` |
| `/ground_truth/odom` | `nav_msgs/Odometry` | ตำแหน่งจริง |
| `/tf` | `tf2_msgs/TFMessage` | `odom` ไป `base_link` |
| `/tf_static` | `tf2_msgs/TFMessage` | ตำแหน่ง lidar บนตัวหุ่น และ `base_footprint` ซึ่งเป็นจุดเดียวกับ `base_link` |
| `/robot_description` | `std_msgs/String` | URDF ให้ RViz วาดหุ่น |
| `/scan` | `sensor_msgs/LaserScan` | lidar |
| `/imu` | `sensor_msgs/Imu` | ทิศจริงของหุ่น และอัตราการหมุนที่สั่งไป ไม่มี noise |
| `/wheel/encoder` | `std_msgs/String` | `ENC:` ตามด้วยจำนวน tick สะสมของแต่ละล้อ: ซ้าย, ขวา ส่วน mecanum: หน้าซ้าย, หน้าขวา, หลังซ้าย, หลังขวา ส่วน omni: 3 หรือ 4 ล้อ ไล่ทวนเข็มนาฬิกาจากด้านหน้า |
| `/wheel/vel` | `geometry_msgs/Twist` | ความเร็วที่คิดจากล้อ |
| `/joint_states` | `sensor_msgs/JointState` | มุมล้อหน้า (เฉพาะหุ่น Ackermann หุ่นอื่นเป็นข้อความว่าง) |
| `/camera/image_raw` | `sensor_msgs/Image` | ภาพจากกล้อง |
| `/collision` | `std_msgs/Bool` | เป็น `true` ตอนที่กำแพงขวางหุ่นอยู่ |
| `/effect_active` | `std_msgs/Bool` | เป็น `true` นาน 3 วินาทีหลัง effect เริ่ม แล้วเป็น `false` |

service มี 2 ตัว เป็น `std_srvs/Trigger` ทั้งคู่: `/actuate_effect` เริ่ม effect ซึ่งเป็นภาพหุ่นยิงพลุนาน 3 วินาที เหมือนกด ACTUATE EFFECT ในแท็บ Drive ส่วน `/reset_pose` พาหุ่นกลับไปที่ spawn pose

`/initialpose` (ปุ่ม 2D Pose Estimate ใน RViz) ไม่ทำให้หุ่นใน sim ย้ายที่ ใช้แค่บอก node localization เช่น AMCL ว่าหุ่นอยู่ตรงไหน แบบเดียวกับหุ่นจริง

ถ้าจะขับจาก node ของตัวเอง ให้สลับเป็น Terminal ในแท็บ Drive ก่อน แอปจะได้หยุด publish `/cmd_vel` หุ่นจะวิ่งตามคำสั่งล่าสุดไปเรื่อย ๆ จนกว่าจะได้คำสั่งใหม่ ถ้าเปิด WATCHDOG ไว้ แล้วไม่มีคำสั่งเข้ามา 0.5 วินาที หุ่นจะหยุดเอง ถ้าเปิดแอปด้วย `ROS_DOMAIN_ID` ให้ตั้งเลขเดียวกันใน terminal ก่อน เช่น `export ROS_DOMAIN_ID=17`

## ทำแผนที่และนำทาง

sim ใช้กับ slam_toolbox และ Nav2 ได้ ติดตั้งครั้งเดียว:

```bash
sudo apt install ros-$ROS_DISTRO-slam-toolbox ros-$ROS_DISTRO-navigation2 ros-$ROS_DISTRO-nav2-bringup
```

กด Launch ในแอปก่อน แล้วเปิดแอปทิ้งไว้ คำสั่งข้างล่างให้รันแยกคนละ terminal

### ทำแผนที่

```bash
ros2 launch slam_toolbox online_async_launch.py use_sim_time:=false
```

```bash
ros2 launch nav2_bringup rviz_launch.py
```

ขับหุ่นในแอปจนเห็นทั้งห้องใน RViz แล้วบันทึกแผนที่เป็น `~/room.yaml`:

```bash
ros2 run nav2_map_server map_saver_cli -f ~/room --ros-args -p save_map_timeout:=10.0
```

### ให้หุ่นวิ่งไปจุดหมาย

ปิด slam_toolbox ด้วย `Ctrl+C` เปิด RViz ไว้เหมือนเดิม แล้วเปิด Nav2 พร้อมแผนที่ที่ทำไว้:

```bash
ros2 launch nav2_bringup bringup_launch.py map:=$HOME/room.yaml
```

ใน RViz กด 2D Pose Estimate แล้วลากลูกศรจากจุดที่หุ่นอยู่ ไปทางที่หุ่นหันหน้า จากนั้นกด Nav2 Goal แล้วลากแบบเดียวกันตรงจุดที่อยากให้ไป

ค่าเริ่มต้นของ Nav2 ใช้ได้กับ tango และ mecanum ส่วน rhino เลี้ยวแบบรถยนต์ ต้องตั้งค่า Nav2 เพิ่มเอง

บน Ubuntu 26.04 (Lyrical) Nav2 ส่ง `/cmd_vel` เป็น `TwistStamped` แต่ sim อ่าน `Twist` ให้สร้างไฟล์ตั้งค่านี้ครั้งเดียว แล้วเติม `params_file:=$HOME/nav2.yaml` ท้ายคำสั่งเปิด Nav2:

```bash
{ cat /opt/ros/lyrical/share/nav2_bringup/params/nav2_params.yaml; printf '\n/**:\n  ros__parameters:\n    enable_stamped_cmd_vel: false\n'; } > ~/nav2.yaml
```

### ใช้กับ package tango_controller

ใช้ launch ของ package แทนคำสั่ง slam_toolbox และ Nav2 ข้างบน ตัวที่สองเปิด RViz ให้ด้วย

```bash
ros2 launch tango_controller mapping.launch.py
```

```bash
ros2 launch tango_controller navigation.launch.py map:=$HOME/room.yaml
```

อย่ารัน `tango_bringup.launch.py` พร้อม sim เพราะเป็นตัวคุมหุ่นจริง และ `/odom` จะชนกับของ sim

## แก้ปัญหา

รันคำสั่งติดตั้งพร้อม `--check` ก่อน สคริปต์จะบอกว่าขาดอะไร

| อาการ | วิธีแก้ |
| --- | --- |
| AppImage เปิดไม่ขึ้น หรือขึ้น `error loading libfuse.so.2` | รัน[คำสั่งติดตั้ง](#ติดตั้ง)อีกครั้ง หรือ `sudo apt install libfuse2t64` (22.04 ใช้ `libfuse2`) |
| Environment Check มีข้อสีแดง | รัน[คำสั่งติดตั้ง](#ติดตั้ง)อีกครั้ง แล้วปิดแอปและเปิดใหม่ |
| แอปขึ้นว่า port 3001 หรือ 9090 ถูกใช้อยู่ | ปิดแอปก่อน หาโปรแกรมที่ใช้ port นั้นด้วย `ss -ltnp \| grep -E ':(3001\|9090) '` ปิดมัน แล้วเปิดแอปใหม่ |
| แอปขึ้นว่า simulation หยุดเพราะ error หรือไม่มีข้อมูลจากหุ่น | ถ้ามี error แท็บ Setup จะแสดงข้อความท้าย ๆ จาก ROS 2 ให้กด Stop แล้วกด Launch ถ้ายังเป็นอีก ให้เปิดแอปด้วย `~/Applications/irish-amr-sim.AppImage 2>&1 \| tee ~/amr.log` แล้วส่ง `amr.log` มาใน [issue](https://github.com/Oscars03/amr-sim-dashboard/issues) |
| หน้าจอดำหรือกระตุกใน VM | เปิด 3D acceleration หรือเปิดแอปด้วย `LIBGL_ALWAYS_SOFTWARE=1 ~/Applications/irish-amr-sim.AppImage --disable-gpu` |
| บน Ubuntu 22.04 หุ่นของเราขยับตอนเพื่อนขับ | เครื่องที่อยู่ในเครือข่ายเดียวกันจะเห็น ROS 2 ของกันและกัน รวมถึง VM ที่ต่อเน็ตแบบ Bridged ให้แต่ละคนใช้เลขไม่ซ้ำกันระหว่าง 0 ถึง 101: `ROS_DOMAIN_ID=17 ~/Applications/irish-amr-sim.AppImage` ([ROS 2 docs](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Intermediate/About-Domain-ID.rst)) |
| บน Ubuntu 24.04 หรือ 26.04 คอมพิวเตอร์เครื่องอื่นไม่เห็นหุ่น | แอปให้ ROS 2 คุยกันแค่ในเครื่องของเรา ถ้าอยากให้เครื่องอื่นเห็น ให้เปิดแอปด้วย `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET ~/Applications/irish-amr-sim.AppImage` |
| อัปเดตไม่ผ่าน | AppImage ต้องอยู่ในโฟลเดอร์ที่เราเขียนได้ เช่น `~/Applications` |
| พิมพ์ `ros2` ใน terminal แล้วขึ้น `command not found` | เปิด terminal ใหม่ หรือรัน `source /opt/ros/jazzy/setup.bash` ใน terminal เดิม (22.04 ใช้ `humble`, 26.04 ใช้ `lyrical`) |

## ผลทดสอบ

| ทดสอบ | ผล |
| --- | --- |
| unit test ของ sim (pytest) | 164/164 |
| unit test ของแอป (vitest) และ lint | 124/124 |
| ขับหุ่นทุกตัวในทุก world | 6/6 |
| `install.sh` บน Ubuntu เปล่า 22.04, 24.04, 26.04 × amd64, arm64 ([CI](.github/workflows/install-smoke.yml)) | 6/6 |
| ไฟล์ `.deb` ของ release บน ROS 2 Humble, Jazzy, Lyrical ที่เพิ่งลงใหม่ × amd64, arm64 ([CI](.github/workflows/release-smoke.yml)) | 6/6 |
| เปิด sim บนเครื่องที่ตั้งค่าผิด (pip, conda, RMW, `ROS_DOMAIN_ID`, port 9090) ทั้ง 6 ระบบเดิม: เปิดได้ หรือบอกว่าผิดตรงไหน ([CI](.github/workflows/launch-check.yml)) | 6/6 |
| อัปเดตจากในแอป (AppImage) | ใช้ได้ |
| software rendering ไม่มี GPU | ใช้ได้ |

![CPU ที่ sim ใช้ แยกตามหุ่น](docs/sim-cpu.svg)

| หุ่น | Lidar | CPU ของ sim ทั้งชุด ใน Square Room | CPU ของ sim ทั้งชุด ใน Shape Room | RAM ของ sim node |
| --- | --- | --- | --- | --- |
| tango | 500 rays, 12 m | 21.1% | 21.6% | 77 MB |
| rhino | 3240 rays, 30 m | 25.2% | 24.5% | 77 ถึง 79 MB |
| mecanum | 3240 rays, 30 m | 23.8% | 23.6% | 77 ถึง 78 MB |

หุ่นทุกตัว publish `/odom` ที่ 20 Hz และ `/scan` กับ `/camera/image_raw` ที่ 10 Hz sim ทั้งชุดใช้ RAM ประมาณ 313 MB ไม่นับหน้าต่างแอป กด Launch ครั้งแรกจะได้ `/odom` ตัวแรกในประมาณ 4.6 วินาที ครั้งต่อ ๆ ไปใช้ 2.5 ถึง 3.0 วินาที

วัดกับ v0.5.0 บน i7-11800H, Ubuntu 24.04 และ ROS 2 Jazzy สั่งให้หุ่นแต่ละตัวขับเป็นวงกลม (0.2 m/s, 0.3 rad/s) นาน 30 วินาที ส่วน rhino วิ่งวงกว้างกว่าเพราะมุมเลี้ยวมีจำกัด ค่าเฉลี่ยจาก 2 รอบ 100% คือ 1 CPU core ถ้ารันใน VM ตัวเลขจะต่างออกไป

## เทียบกับ simulator อื่น

ข้อมูลจากเอกสารของแต่ละโปรเจกต์ อ่านเมื่อ 2026-12-12 เรายังไม่ได้วัดเทียบกันตรง ๆ

| | IRiSH AMR Sim | Stage ([stage_ros2](https://github.com/tuw-robotics/stage_ros2)) | Flatland ([ros2 branch](https://github.com/avidbots/flatland/tree/ros2)) | turtlesim | Gazebo Harmonic |
| --- | --- | --- | --- | --- | --- |
| มิติ | 2D | 2.5D | 2.5D | 2D | 3D |
| ติดตั้ง | สคริปต์เดียว แอป build มาแล้ว | build จาก source | build จาก source | apt | apt ([docs](https://gazebosim.org/docs/latest/ros_installation/)) |
| 2D lidar | ✅ แยกตามหุ่น ตั้งใน URDF | ✅ | ✅ | ❌ | ✅ ([sensors](https://gazebosim.org/docs/harmonic/sensors/)) |
| แบบการขับ | diff drive, Ackermann, mecanum, omni | diff drive, omni, car ([source](https://github.com/tuw-robotics/Stage/blob/master/libstage/model_position.cc)) | diff drive, tricycle ([docs](https://flatland-simulator.readthedocs.io/)) | ไม่มี เต่าวิ่งตาม `/turtle1/cmd_vel` | diff drive, Ackermann, mecanum ([systems](https://gazebosim.org/api/sim/8/namespacegz_1_1sim_1_1systems.html)) |
| รูปแบบไฟล์ world | JSON วาดในแอปหรือ import จากแผนที่ ROS | world file | YAML + รูปแผนที่ | ไม่มี | SDF |
| UI | แอป: launch ขับ สร้างหุ่นและ world | หน้าต่างของ Stage, RViz | flatland_viz หรือ RViz | หน้าต่าง Qt | Gazebo GUI |
| หลายหุ่นพร้อมกัน | ❌ | ✅ | ✅ ([docs](https://flatland-simulator.readthedocs.io/en/latest/core_functions/world.html)) | ✅ | ✅ ([docs](https://gazebosim.org/docs/harmonic/spawn_urdf/)) |

พัฒนาที่ IRiSH (Intelligent Robot and Industrial System Hub)
