# IRiSH AMR Simulator

[English](README.md) | ไทย

simulator หุ่นยนต์เคลื่อนที่แบบ 2D บน ROS 2 มาพร้อมแอป dashboard สำหรับเปิด sim ขับหุ่น และสร้างหุ่นหรือแผนที่ใหม่ได้โดยไม่ต้องพิมพ์คำสั่ง ROS มีหุ่น 3 ตัว (tango, rhino, mecanum) และแผนที่ 2 แผ่น (Square Room และ Shape Room) sim publish `/odom`, `/scan`, `/imu` และ `/camera/image_raw` ทำให้ node ROS 2 ที่เขียนเองใช้งานได้เหมือนหุ่นจริง

[ดาวน์โหลดเวอร์ชันล่าสุด](https://github.com/Oscars03/amr-sim-dashboard/releases/latest)

## ติดตั้ง

ใช้ได้กับ Ubuntu 22.04, 24.04 หรือ 26.04 ทั้ง x86_64 และ arm64 ถ้าใช้ Windows หรือ macOS ให้ลง Ubuntu ใน VM (VirtualBox, VMware, UTM) ให้ RAM อย่างน้อย 4 GB, 2 CPU และเปิด 3D acceleration

เปิด terminal แล้วรันบรรทัดนี้ โดยไม่ต้องใส่ `sudo`:

```bash
bash <(wget -qO- https://raw.githubusercontent.com/Oscars03/amr-sim-dashboard/main/install.sh)
```

สคริปต์จะแสดงก่อนว่าเครื่องมีอะไรแล้วและขาดอะไร แล้วลงส่วนที่ขาดให้เอง ตามลำดับนี้:

1. ROS 2 apt repository
2. ROS 2 Desktop ซึ่งมี RViz มาด้วย: Humble บน 22.04, Jazzy บน 24.04, Lyrical บน 26.04 ถ้ามี ROS 2 Desktop อยู่แล้วจะข้ามข้อนี้
3. rosbridge และ rosapi
4. numpy
5. libfuse2 ซึ่ง AppImage ต้องใช้ตอนเปิด
6. ไลบรารีของ Electron (ลงเฉพาะตัวที่ขาด)
7. เพิ่มบรรทัดใน `~/.bashrc` ให้พิมพ์ `ros2` ได้ในทุก terminal ที่เปิดใหม่
8. ตัวแอป เก็บไว้ที่ `~/Applications/irish-amr-sim.AppImage`
9. ไอคอนในเมนู

ของเดิมที่มีอยู่จะไม่หาย ถ้ามี ROS 2 แล้วจะลงเพิ่มเฉพาะ package ที่ขาด ส่วนตัวแอปจะถูกแทนที่เมื่อมีเวอร์ชันใหม่กว่าเท่านั้น ถ้าเคยลงแอปจาก `.deb` ไว้ด้วย สคริปต์จะถามว่าจะลบตัวนั้นไหม

`sudo` จะขอรหัสผ่านครั้งเดียวก่อนเริ่มขั้นแรก รันซ้ำเมื่อไรก็ได้ และ `--check` จะแค่รายงานโดยไม่ลงอะไร

การอัปเดตไม่ต้องทำอะไร แอปเช็คเวอร์ชันใหม่ทุกครั้งที่เปิด หรือกด ⟳ (Check for updates) ที่มุมขวาบน แล้วกด Update Now และ Restart now ก็ได้ ไม่ต้องใส่รหัสผ่าน

## ใช้งาน

1. เปิด IRiSH AMR Simulator จากเมนู หน้าต่าง Environment Check ควรเขียวทุกข้อ
2. เลือก Robot และ World ตั้ง spawn pose ถ้าต้องการ แล้วกด Launch สถานะจะเปลี่ยนจาก `LAUNCHING` เป็น `RUNNING` และหุ่นจะขึ้นบนแผนที่
3. คลิกที่แผนที่ แล้วขับด้วยคีย์บอร์ดหรือปุ่มบนจอ กล้องจะตามหุ่นไปเอง หมุนล้อเมาส์เพื่อซูม กดปุ่มกลางค้างแล้วลากเพื่อดูรอบ ๆ และกด Center เพื่อกลับมาที่หุ่น

| ปุ่ม | ทำอะไร |
| --- | --- |
| `I` / `,` | เดินหน้า / ถอย |
| `J` / `L` | เลี้ยวซ้าย / ขวา |
| `U` `O` `M` `.` | เฉียง |
| `K` | หยุด |
| `W` / `X`, `E` / `C` | เพิ่ม / ลดความเร็ว เดินหน้าและเลี้ยว |
| กด `Shift` ค้าง | สไลด์ข้าง (หุ่น mecanum และ omni) |

`Ctrl+K` เปิด command palette และ `?` แสดงปุ่มลัดทั้งหมด

ทำอย่างอื่นได้อีก:

- สลับจาก Web control เป็น Terminal ให้ node ของตัวเองหรือ `teleop_twist_keyboard` เป็นตัว publish `/cmd_vel` แทน
- ดู topic และ service ใน Topic Monitor
- สร้างหุ่นจากฟอร์ม (diff drive, Ackermann, mecanum หรือ omni) แอปจะเขียน URDF ให้
- วาดแผนที่เอง หรือ import แผนที่ ROS (`.pgm` + `.yaml` จาก `map_saver`)

ใช้เสร็จแล้วกด Stop ถ้าหุ่นไม่ขยับนาน 1 ชั่วโมง sim จะหยุดเอง

## ROS 2 topic

ตอน sim ขึ้น `RUNNING` node ROS 2 ตัวไหนในเครื่องเดียวกันก็ใช้ topic เหล่านี้ได้ ลองเปิด terminal แล้วรัน `ros2 topic echo /odom`

| Topic | Type | ทิศทาง |
| --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/Twist` | เข้า sim: ขับหุ่น |
| `/odom` | `nav_msgs/Odometry` | ออกจาก sim: odometry จากล้อ |
| `/ground_truth/odom` | `nav_msgs/Odometry` | ออกจาก sim: ตำแหน่งจริง |
| `/scan` | `sensor_msgs/LaserScan` | ออกจาก sim |
| `/imu` | `sensor_msgs/Imu` | ออกจาก sim |
| `/joint_states` | `sensor_msgs/JointState` | ออกจาก sim |
| `/camera/image_raw` | `sensor_msgs/Image` | ออกจาก sim |
| `/collision` | `std_msgs/Bool` | ออกจาก sim |
| `/reset_pose` (service) | `std_srvs/Trigger` | เข้า sim: พาหุ่นกลับไปที่ spawn pose |

`/initialpose` (ปุ่ม 2D Pose Estimate ใน RViz) ไม่ย้ายหุ่น เหมือนหุ่นจริง topic นี้มีไว้บอก node localization เช่น AMCL เท่านั้น

ถ้าจะขับจาก node ของตัวเอง ให้กด Terminal ในแอปก่อน แอปจะได้หยุด publish `/cmd_vel` หุ่นจะวิ่งตามคำสั่งล่าสุดไปเรื่อย ๆ จนกว่าจะได้คำสั่งใหม่ ถ้าอยากให้หยุดเองใน 0.5 วินาทีหลังคำสั่งขาด ให้เปิด watchdog ในแอป ถ้าเปิดแอปด้วย `ROS_DOMAIN_ID` ให้ใช้เลขเดียวกันใน terminal

## แก้ปัญหา

รัน `install.sh --check` ก่อน สคริปต์จะบอกว่าขาดอะไร

| อาการ | วิธีแก้ |
| --- | --- |
| AppImage เปิดไม่ขึ้น หรือขึ้น `error loading libfuse.so.2` | รัน `install.sh` หรือ `sudo apt install libfuse2t64` (22.04 ใช้ `libfuse2`) |
| Environment Check มีข้อสีแดง | รัน `install.sh` จะลงเฉพาะส่วนที่ขาด |
| กด Launch แล้วค้าง หรือขึ้นว่า port ถูกใช้อยู่ | มีโปรแกรมอื่นจับพอร์ต 3001 หรือ 9090 อยู่ หาด้วย `ss -ltnp \| grep -E ':(3001\|9090) '` ปิดโปรแกรมนั้นแล้วเปิดแอปใหม่ |
| หน้าจอดำหรือกระตุกใน VM | เปิด 3D acceleration หรือเปิดแอปด้วย `LIBGL_ALWAYS_SOFTWARE=1 ~/Applications/irish-amr-sim.AppImage --disable-gpu` |
| ในห้องเรียน หุ่นของเราขยับตอนเพื่อนขับ | VM ที่ต่อเน็ตแบบ Bridged จะเห็น ROS 2 ของเครื่องอื่น ให้ใช้ NAT หรือให้แต่ละคนใช้เลขไม่ซ้ำกันระหว่าง 0 ถึง 101: `ROS_DOMAIN_ID=17 ~/Applications/irish-amr-sim.AppImage` ([ROS 2 docs](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Intermediate/About-Domain-ID.rst)) |
| อัปเดตไม่ผ่าน | AppImage ต้องอยู่ในโฟลเดอร์ที่เราเขียนได้ เช่น `~/Applications` |
| พิมพ์ `ros2` ใน terminal แล้วขึ้น `command not found` | เปิด terminal ใหม่ หรือรัน `source /opt/ros/<distro>/setup.bash` ใน terminal เดิม |

## ผลทดสอบ (v0.5.1)

| ทดสอบ | ผล |
| --- | --- |
| unit test ฝั่ง sim (pytest) | 147/147 |
| unit test ฝั่ง dashboard (vitest) และ lint | 117/117 |
| ขับหุ่นทุกตัวในทุกแผนที่ | 6/6 |
| topic ทุกตัวในตารางด้านบน ทั้งเข้าและออก กับหุ่นทั้ง 3 ตัว | ใช้ได้ |
| `install.sh` บน Ubuntu เปล่า 22.04, 24.04, 26.04 × amd64, arm64 ([CI](.github/workflows/install-smoke.yml)) | 6/6 |
| ไฟล์ release บน ROS 2 Humble, Jazzy, Lyrical × amd64, arm64 ([CI](.github/workflows/release-smoke.yml)) | 6/6 |
| อัปเดตจากในแอป (AppImage) | ใช้ได้ |
| software rendering ไม่มี GPU | ใช้ได้ |

![CPU ที่ sim ใช้ แยกตามหุ่น](docs/sim-cpu.svg)

| หุ่น | Lidar | CPU ใน room | CPU ใน office | RAM ของ sim node |
| --- | --- | --- | --- | --- |
| tango | 500 rays, 12 m | 21.1% | 21.6% | 77 MB |
| rhino | 3240 rays, 30 m | 25.2% | 24.5% | 77 ถึง 79 MB |
| mecanum | 3240 rays, 30 m | 23.8% | 23.6% | 77 ถึง 78 MB |

หุ่นทุกตัว publish `/odom` ที่ 20 Hz และ `/scan` กับ `/camera/image_raw` ที่ 10 Hz CPU และ RAM วัดบน v0.5.0 ซึ่งโค้ด sim เหมือนกัน sim ทั้งชุดใช้ RAM ประมาณ 313 MB ไม่นับหน้าต่างแอป การ launch ครั้งแรกใช้ประมาณ 4.6 วินาทีกว่าจะได้ `/odom` ครั้งต่อไป 2.5 ถึง 3.0 วินาที

วัดบน i7-11800H, Ubuntu 24.04, ROS 2 Jazzy ขับเป็นวงกลม (0.2 m/s, 0.3 rad/s) นาน 30 วินาที ค่าเฉลี่ย 2 รอบ 100% เท่ากับ 1 CPU core ถ้ารันใน VM ตัวเลขจะต่างออกไป

## เทียบกับ simulator อื่น

ข้อมูลจากเอกสารของแต่ละตัว อ่านเมื่อ 2026-12-12 ยังไม่ได้วัดเทียบกันในเครื่องเดียวกัน

| | IRiSH AMR Sim | Stage ([stage_ros2](https://github.com/tuw-robotics/stage_ros2)) | Flatland ([ros2 branch](https://github.com/avidbots/flatland/tree/ros2)) | turtlesim | Gazebo Harmonic |
| --- | --- | --- | --- | --- | --- |
| มิติ | 2D | 2.5D | 2.5D | 2D | 3D |
| ติดตั้ง | สคริปต์เดียว แอป build มาแล้ว | build จาก source | build จาก source | apt | apt ([docs](https://gazebosim.org/docs/latest/ros_installation/)) |
| 2D lidar | ✅ ตั้งแยกต่อหุ่นใน URDF | ✅ | ✅ | ❌ | ✅ ([sensors](https://gazebosim.org/docs/harmonic/sensors/)) |
| แบบการขับ | diff drive, Ackermann, mecanum, omni | Twist, Ackermann | diff drive, tricycle ([docs](https://flatland-simulator.readthedocs.io/)) | Twist | diff drive, Ackermann, mecanum ([systems](https://gazebosim.org/api/sim/8/namespacegz_1_1sim_1_1systems.html)) |
| แผนที่ | JSON, import แผนที่ ROS, วาดในแอป | world file | YAML + รูปแผนที่ | ไม่มี | SDF |
| หน้าจอ | dashboard: launch, teleop, สร้างหุ่นและแผนที่ | RViz | flatland_viz หรือ RViz | หน้าต่าง Qt | Gazebo GUI |
| หลายหุ่นพร้อมกัน | ❌ | ✅ | ผ่าน spawn service | ✅ | เอกสารไม่ได้บอก |
