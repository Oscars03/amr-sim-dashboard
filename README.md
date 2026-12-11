# IRiSH AMR Simulator

Dashboard สำหรับจำลองและควบคุม AMR (Autonomous Mobile Robot) แบบ 2D — Electron + React
ต่อกับ ROS 2 ผ่าน rosbridge WebSocket แล้วสั่งรัน sim node (`amr_2dsim`) ให้อัตโนมัติ

[ดาวน์โหลดเวอร์ชันล่าสุด](https://github.com/Oscars03/amr-sim-dashboard/releases/latest) · รองรับ x86_64 และ arm64
· [ติดตั้งบนเครื่องใหม่ด้วยคำสั่งเดียว](#ติดตั้งบนเครื่องใหม่-แนะนำ) · [แก้ปัญหา](#แก้ปัญหา-troubleshooting) · [ผลทดสอบ](#ผลทดสอบ-v050)

---

## Features

### ควบคุม Simulation
* เลือก **robot + world** จากรายการแล้วกด **Launch** — แอปสั่ง `ros2 launch amr_2dsim sim_bringup.launch.py`
  ให้เอง (ยก sim node + rosbridge + rosapi + robot_state_publisher ขึ้นพร้อมกัน) ไม่ต้องพิมพ์คำสั่ง ROS เอง
* **Teleop จาก UI** — D-pad บนจอ หรือคีย์บอร์ด: `I` เดินหน้า, `,` ถอย, `J`/`L` เลี้ยวซ้าย/ขวา,
  `U`/`O` เฉียงหน้า, `M`/`.` เฉียงหลัง, `K` เบรกฉุกเฉิน, กด `Shift` ค้าง = โหมด **holonomic (omni)**
* ปรับความเร็วสด ๆ — `W`/`X` เพิ่ม/ลด linear speed, `E`/`C` เพิ่ม/ลด turn speed
* สลับ **Web control ↔ Terminal** ได้ — โหมด Terminal จะปล่อย `/cmd_vel` ให้ node อื่น
  (เช่น `teleop_twist_keyboard` หรือ Nav2) คุมแทน
* ตั้ง **spawn pose** (x, y, yaw) เอง, ปุ่ม *Use Current* ดึง pose ปัจจุบันของหุ่นมาเป็นจุดเกิด,
  และ Reset หุ่นกลับจุด spawn ได้ทันที
* **Idle watchdog** — ถ้าหุ่นไม่ขยับเกิน 1 ชั่วโมง sim จะถูก stop อัตโนมัติ กัน dashboard
  ที่เปิดค้างข้ามคืนกิน CPU ทิ้ง

### แสดงผลและตรวจสอบ
* แผนที่ 2D สด: robot marker จาก `/odom`, zoom / pan / rotate,
  โหมด **Follow** ให้กล้องเกาะหุ่น และปุ่ม Center
* **Topic Monitor** — ดู topic/service ที่มีอยู่จริงใน ROS graph (ผ่าน `rosapi`)
* **Environment Check** ตอนเปิดแอป — ตรวจ ROS distro, package `amr_2dsim`, `rosapi`
  และ rosbridge ด้วย `ros2 pkg prefix` แล้วบอกตรง ๆ ว่าอะไรขาด
* ตัวบ่งชี้ **collision** และปุ่ม **Trigger Mission Actuator** (`/actuate_effect`)

### สร้าง Robot เอง
* ฟอร์มกรอกค่า identity / geometry / wheels / sensors → generate URDF พร้อมบล็อก `<amr_sim_config>` ให้เลย
* รองรับ kinematic model: `diff_drive`, `ackermann`, `mecanum`, `omni`

### สร้าง World เอง
* วาดแผนที่ 2D ในแอป — zoom, pan, undo/redo ย้อนได้ลึก 100 ขั้น
* **Import แผนที่จาก ROS** ได้ตรง ๆ (`.pgm` + `.yaml` ที่ได้จาก `map_saver`) พร้อม preview และหมุนแผนที่ก่อนบันทึก

### ตัวแอป
* **Auto-update** ผ่าน electron-updater — มีเวอร์ชันใหม่จะแจ้งและโหลดให้ในแอปเลย
* Single-instance lock (กันเปิดซ้ำ), map server (พอร์ต 3001) fork ให้อัตโนมัติ
* **Command Palette** `Ctrl+K`, คู่มือคีย์ลัด `?`, ธีม dark/light

---

## OS Compatibility

แอปนี้ **ไม่ได้ bundle ROS 2 runtime มาให้** — เครื่องปลายทางต้องมี ROS 2 ติดตั้งอยู่แล้ว
(ตัว sim workspace ที่ build แล้วถูก bundle มาในไฟล์ติดตั้งให้เรียบร้อย)

| สภาพแวดล้อม | สถานะ |
| --- | --- |
| **Ubuntu 24.04 + ROS 2 Jazzy** | ✅ ไฟล์ release ใช้ได้เลย (Python 3.12) |
| **Ubuntu 22.04 + ROS 2 Humble** | ✅ ไฟล์ release ตัวเดียวกันใช้ได้เลย (Python 3.10) |
| **ROS 2 Lyrical** | ✅ ไฟล์ release ตัวเดียวกันใช้ได้เลย (Python 3.14) |
| x86_64 / amd64 | ✅ มีไฟล์ release ให้โหลด |
| arm64 | ✅ มีไฟล์ release ให้โหลด ตั้งแต่ v0.4.2 (Raspberry Pi 5, Jetson, Ubuntu บน Apple Silicon) |
| macOS / Windows | ❌ ตรง ๆ ไม่ได้ — แต่รันผ่าน VM ได้ [ดูวิธี](#macos--windows--ต้องผ่าน-vm) |

ไฟล์ release **ไฟล์เดียวใช้ได้ทุก distro ข้างบน** — แยกกันแค่ architecture เท่านั้น เป็นเพราะ
ROS package ทั้งสามตัว (`amr_2dsim`, `amr_navigation`, `amr_explorer`) เป็น `ament_python`
ล้วน ไม่มี compiled extension สักไฟล์ (ตรวจแล้ว: `.so` 0 ไฟล์ในทั้ง workspace) ส่วน ROS
runtime ใช้ของเครื่องปลายทาง ที่ต้องแยก build ตาม architecture คือตัว Electron เท่านั้น

ไม่ใช่การอนุมาน — ทุก release จะถูกทดสอบอัตโนมัติด้วย
[`release-smoke.yml`](.github/workflows/release-smoke.yml) ที่ลง `.deb` จริงลงคอนเทนเนอร์
`ros:<distro>-ros-base` สะอาด ๆ **3 distro × 2 architecture = 6 job** แล้วเช็คว่า sim launch
ขึ้นและ topic (`/odom` `/scan` `/camera/image_raw` `/joint_states`) กับ rosbridge ทำงานครบ
ฝั่ง arm64 รันบน runner ที่เป็น arm64 จริง ไม่ใช่ qemu
([ผลของ v0.4.1](https://github.com/Oscars03/amr-sim-dashboard/actions/runs/35331403642) —
ตอนนั้นยังมีแต่ amd64)

> ชื่อไฟล์ยังมี `_jazzy_` ติดอยู่ด้วยเหตุผลทางประวัติศาสตร์ — เป็นแค่ชื่อ ไม่ได้แปลว่าใช้ได้แค่ Jazzy

### macOS / Windows — ต้องผ่าน VM

map server อ่าน `/opt/ros/<distro>/setup.bash` ตรง ๆ และ rosbridge ติดตั้งผ่าน `apt` —
ทั้งสองอย่างไม่มีบน macOS/Windows จึงรันแบบ native ไม่ได้ ทางออกคือลง **Ubuntu ใน VM**
แล้วทำตามขั้นตอนฝั่ง Linux ทุกอย่างตามปกติ ไม่ต้องตั้งค่าอะไรเพิ่มเป็นพิเศษ

| เครื่องคุณ | ตัวที่ใช้ได้ | ไฟล์ release ที่ต้องโหลด |
| --- | --- | --- |
| Windows (x86) | VirtualBox · VMware Workstation · Hyper-V | `x86_64` (AppImage) / `amd64` (deb) |
| Mac Intel | VirtualBox · VMware Fusion | `x86_64` / `amd64` |
| Mac Apple Silicon (M1–M4) | UTM · VMware Fusion · Parallels | **`arm64`** — Ubuntu บน Apple Silicon เป็น arm64 |

* ให้ VM อย่างน้อย **4 GB RAM / 2 vCPU** และเปิด 3D acceleration — dashboard เป็น Electron
  ที่วาด canvas สดตลอดเวลา
* rosbridge (9090) กับ map server (3001) อยู่ใน VM ทั้งคู่ ไม่ต้อง forward port ออกมา
  นอกจากจะอยากเปิด dashboard จากฝั่ง host
* snapshot ไว้ก่อนลง ROS 2 ช่วยประหยัดเวลาตอนพัง

> **WSL2 บน Windows 11** เป็นอีกทางที่น่าจะใช้ได้ (WSLg รัน GUI app ได้) แต่ **ยังไม่ได้ทดสอบ
> กับแอปนี้** ถ้าจะลอง เตรียมเจอสองจุด: AppImage ต้องการ `libfuse2` (หรือใช้
> `--appimage-extract-and-run`) และ DDS discovery ของ ROS 2 ใน WSL2 เคยมีปัญหาเรื่อง
> multicast — เคสนี้ทุก node อยู่ใน instance เดียวกันจึงไม่น่ากระทบ แต่ยืนยันให้ไม่ได้

---

## Download & Install (ฉบับเต็ม)

### ติดตั้งบนเครื่องใหม่ (แนะนำ)

ใช้กับ Ubuntu 22.04 / 24.04 / 26.04 ได้ทั้ง x86_64 และ arm64 รวมถึง Ubuntu ใน VM
เปิด Terminal แล้ววางคำสั่งนี้ **โดยไม่ต้องใส่ `sudo` นำหน้า** (สคริปต์จะขอรหัสผ่านเองเฉพาะข้อที่ต้องใช้ `apt`):

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/Oscars03/amr-sim-dashboard/main/install.sh)
```

ขั้นแรกสคริปต์จะ**เช็คก่อนว่าเครื่องมีอะไรอยู่แล้ว** แล้วแสดงรายการ ✅/❌ ยังไม่ลงอะไรในขั้นนี้
จากนั้นถามทีละข้อ เฉพาะข้อที่ยังขาด เรียงตามลำดับในตาราง: กด Enter = ลง, พิมพ์ `n` = ข้าม
ถ้าข้อไหนต้องมีข้อก่อนหน้าแต่ข้อนั้นถูกข้ามไป สคริปต์จะข้ามให้เองและบอกเหตุผล

| # | ส่วน | ลงอะไร |
| --- | --- | --- |
| 1 | UTF-8 locale | `locales` (ตามขั้นตอนของ docs.ros.org) |
| 2 | ROS 2 apt repository | `ros2-apt-source` (วิธีเดียวกับ docs.ros.org) |
| 3 | ROS 2 | `ros-<distro>-ros-base`: 22.04 → Humble, 24.04 → Jazzy, 26.04 → Lyrical |
| 4 | rosbridge + rosapi | `ros-<distro>-rosbridge-suite` |
| 5 | numpy | `python3-numpy` |
| 6 | FUSE 2 (AppImage ใช้เปิดตัวเอง) | `libfuse2` (22.04) / `libfuse2t64` (24.04 ขึ้นไป) |
| 7 | ไลบรารีของ Electron | ลงเฉพาะตัวที่ขาด (Ubuntu แบบ desktop มักมีครบอยู่แล้ว) |
| 8 | Nav2 + SLAM Toolbox + RViz *(เสริม: ถ้ากด Enter เฉย ๆ จะข้าม)* | `ros-<distro>-navigation2`, `-nav2-bringup`, `-slam-toolbox`, `-rviz2` |
| 9 | ตัวแอป | AppImage ล่าสุดจาก Releases → `~/Applications/irish-amr-sim.AppImage` |
| 10 | ไอคอนในเมนู | `~/.local/share/applications/irish-amr-sim.desktop` |

* `--check` = เช็คอย่างเดียว ไม่ลงอะไร · `--yes` = ลงทุกข้อโดยไม่ถาม รวมข้อเสริมด้วย
* ลงไม่ครบก็รันซ้ำได้ รอบถัดไปจะถามเฉพาะข้อที่ยังขาด
* ถ้าเครื่องมี ROS 2 อยู่แล้ว สคริปต์จะใช้ distro นั้น โดยเลือกตามลำดับเดียวกับที่แอปใช้ (Lyrical → Jazzy → Humble)

**ทำไมเลือก AppImage:** กดอัปเดตจากในแอปได้โดยไม่ต้องใส่รหัสผ่าน เพราะแอปเขียนทับไฟล์ของตัวเองได้เลย
ส่วน `.deb` อัปเดตผ่าน `pkexec dpkg -i` ซึ่งต้องใส่รหัสผ่านทุกครั้ง และยังมีบั๊กค้างอยู่ ([ดูข้างล่าง](#แก้ปัญหา-troubleshooting))

### ติดตั้งเองทีละขั้น

#### 1. ติดตั้ง ROS 2 + dependencies

```bash
# ROS 2 (แนะนำ Jazzy บน Ubuntu 24.04) — ดู https://docs.ros.org/
sudo apt install ros-jazzy-rosbridge-suite python3-numpy libfuse2t64   # 22.04: libfuse2
```

`rosbridge-suite` ต้องมีเสมอ เพราะ dashboard คุยกับ ROS ผ่านมันที่พอร์ต 9090 และมี `rosapi`
ติดมาด้วย ซึ่งเป็นตัวที่ทำให้ Topic Monitor ใช้งานได้ ส่วน `libfuse2` เป็นสิ่งที่ AppImage ต้องใช้:
Ubuntu ตั้งแต่ 22.04 ขึ้นไปไม่ได้ลง FUSE 2 มาให้ และใน 24.04 แพ็กเกจนี้เปลี่ยนชื่อเป็น `libfuse2t64`
([AppImage docs](https://docs.appimage.org/user-guide/troubleshooting/fuse.html))

> **Ubuntu Server / minimal ที่ไม่มี desktop** จะไม่มีไลบรารีที่ Electron ต้องใช้ติดมาให้ด้วย
> ให้รัน `install.sh` ข้อ 7 จะเช็คแล้วลงเฉพาะตัวที่ขาดให้

#### 2. โหลดตัวแอป

โหลด `.AppImage` จาก [GitHub Releases](https://github.com/Oscars03/amr-sim-dashboard/releases/latest)
ให้ตรงกับ architecture ของเครื่อง: ถ้า `uname -m` ตอบ `x86_64` ให้เอาไฟล์ `_x86_64` ถ้าตอบ `aarch64`
ให้เอา `_arm64` แล้ว**ตั้งชื่อใหม่ให้ไม่มีเลขเวอร์ชัน** เวลาอัปเดตจากในแอปจะได้เขียนทับไฟล์เดิมชื่อเดิม:

```bash
mkdir -p ~/Applications
mv irish-amr-sim_*_x86_64.AppImage ~/Applications/irish-amr-sim.AppImage
chmod +x ~/Applications/irish-amr-sim.AppImage
~/Applications/irish-amr-sim.AppImage
```

ไฟล์นี้คือ**ฉบับเต็ม**: มี ROS 2 workspace ที่ build แล้ว (`simamr_ws/install`) อยู่ในตัว
เปิดแล้วใช้ได้เลย ไม่ต้อง clone repo หรือ `colcon build` เอง

#### 3. เช็คว่าพร้อมใช้

เปิดแอปครั้งแรกจะมีหน้าต่าง **Environment Check** ขึ้นมาบอกสถานะทุกอย่าง ได้แก่ ROS distro, `amr_2dsim`,
`rosapi` และ rosbridge ถ้าเขียวหมดก็กด Launch ได้เลย

### อัปเดตจากในแอป

แอปเช็คเวอร์ชันใหม่เองทุกครั้งที่เปิด หรือจะกดปุ่ม ⟳ (**Check for updates**) ที่มุมขวาบนของหน้า Dashboard ก็ได้

1. จะมีกล่อง **Update Available** ขึ้นมาบอกเวอร์ชันปัจจุบัน → เวอร์ชันใหม่ ให้กด **Update Now**
2. รอแถบโหลดถึง 100% จนขึ้น *Update ready — restart to apply* แล้วกด **Restart now**
3. แอปจะปิดแล้วเปิดใหม่เป็นเวอร์ชันใหม่เอง

| วิธีติดตั้ง | อัปเดตจากในแอป |
| --- | --- |
| **AppImage** (ที่ `install.sh` ลงให้) | ✅ ไม่ต้องใส่รหัสผ่าน แอปเขียนทับ `~/Applications/irish-amr-sim.AppImage` ในชื่อเดิม ไอคอนในเมนูจึงยังใช้ได้ |
| **`.deb`** จาก Releases หรือที่ build เองด้วย `build_deb.sh` | ⚠️ ได้ แต่จะมีหน้าต่างขอรหัสผ่าน (pkexec) ตอนติดตั้ง และมีบั๊กค้างอยู่ [ดูข้างล่าง](#แก้ปัญหา-troubleshooting) |

แต่ละ GitHub Release มี `.AppImage`, `.deb` และไฟล์ feed `latest-linux.yml` (x86_64) กับ
`latest-linux-arm64.yml` (arm64) electron-updater จะเลือกไฟล์ให้ตรงกับวิธีที่ติดตั้งมาเอง
โดยดูจาก `resources/package-type` ว่าเครื่องนี้ลงมาแบบไหน

> เวอร์ชันก่อน v0.4.0 อัปเดตได้แค่ `.AppImage` เครื่องที่ลงด้วย `.deb` รุ่นเก่าจะเห็นว่ามีเวอร์ชันใหม่
> แต่โหลดไม่สำเร็จ ให้ลง `.deb` ของ v0.4.0 ขึ้นไปทับหนึ่งรอบ รอบต่อ ๆ ไปจะอัปเดตเองได้

### ทางเลือก: ติดตั้งเป็น `.deb` ทั้งระบบ

`.deb` จาก Releases ลงได้ตรง ๆ อยู่แล้ว (`sudo dpkg -i irish-amr-sim_*_amd64.deb`) — ส่วน
วิธีข้างล่างนี้คือ build เองจากซอร์ส สำหรับเครื่องที่อยากให้ `colcon build` ตอนติดตั้ง:

```bash
git clone https://github.com/Oscars03/amr-sim-dashboard.git
cd amr-sim-dashboard && npm install
./build_deb.sh                    # ถามเวอร์ชัน + architecture (amd64 / arm64)
sudo dpkg -i irish-amr-simulator_*.deb
```

`.deb` ตัวนี้ `colcon build` workspace ให้เองตอนติดตั้ง (`postinst`) จึงใช้ได้กับ ROS distro
ที่เครื่องปลายทางมีจริง ไม่ผูกกับ Jazzy — แต่เครื่องนั้นต้องมี `python3-colcon-common-extensions`

---

## Example Use

**สถานการณ์**: อยากลองขับหุ่น diff-drive ในห้องสี่เหลี่ยม แล้วเอาแผนที่จริงที่ SLAM ไว้มาใช้ต่อ

1. **เปิดแอป** → รอ Environment Check ขึ้นเขียวครบ → ปิดหน้าต่าง
2. **เลือกของที่จะรัน** — dropdown `Robot` เลือก `tango`, `World` เลือก `Square Room`
   แล้วตั้ง spawn pose เป็น `x=0, y=0, yaw=0°`
3. **กด Launch** — สถานะบนหัวจะไล่จาก `LAUNCHING` → `RUNNING` แล้วหุ่นจะโผล่บนแผนที่
   (`/scan` ไม่ได้วาดบนแผนที่ ดูได้ใน Topic Monitor หรือ RViz)
4. **ขับดู** — คลิกพื้นที่แผนที่ให้ focus แล้วกด `I` เดินหน้า, `J`/`L` เลี้ยว, `K` เบรก
   ถ้าอยากเร็วขึ้นกด `W` รัว ๆ · เปิด **Follow** ให้กล้องเกาะหุ่นเวลาขับไกล ๆ
5. **ลอง holonomic** — กด `Shift` ค้างไว้แล้วกด `J`/`L` หุ่นจะสไลด์ข้างแทนการเลี้ยว
   (ใช้ได้เมื่อ robot เป็น `mecanum` / `omni`)
6. **เอาแผนที่จริงมาใช้** — ไปหน้า *Create World* → **Import ROS Map** → อัปโหลด `.pgm` + `.yaml`
   จาก `ros2 run nav2_map_server map_saver_cli` → หมุนให้ถูกทิศใน preview → Save
   แล้วกลับหน้าหลัก เลือก world ที่เพิ่งสร้างแล้ว Launch ใหม่
7. **อยากได้หุ่นทรงอื่น** — หน้า *Create Robot* กรอก wheel base / robot radius / kinematic model
   (เช่น `ackermann` สำหรับรถบังคับเลี้ยวหน้า) → Save ได้ URDF ใหม่โผล่ใน dropdown ทันที
8. **เลิกใช้** — กด **Stop** (หรือปล่อยไว้เฉย ๆ 1 ชั่วโมง watchdog จะ stop ให้เอง)

อยากให้ Nav2 หรือ node อื่นขับแทน: สลับเป็นโหมด **Terminal** แล้ว publish `/cmd_vel` เข้ามาได้เลย
dashboard จะหยุดส่ง twist ของตัวเองแต่ยังวาดผลลัพธ์ให้ดูตามปกติ

---

## แก้ปัญหา (Troubleshooting)

ถ้าไม่แน่ใจว่าขาดอะไร ให้รัน `bash install.sh --check` ก่อน (หรือใช้คำสั่ง `curl` เดียวกับตอนติดตั้ง แล้วต่อท้ายด้วย ` --check`)

| อาการ | สาเหตุ | วิธีแก้ |
| --- | --- | --- |
| ดับเบิลคลิก AppImage แล้วไม่มีอะไรขึ้น หรือ terminal ขึ้น `dlopen(): error loading libfuse.so.2` | Ubuntu 22.04 ขึ้นไปไม่มี FUSE 2 มาให้ | รัน `install.sh` (ข้อ 6) หรือ `sudo apt install libfuse2t64` (22.04: `libfuse2`) ถ้าไม่อยากลง ใช้ `~/Applications/irish-amr-sim.AppImage --appimage-extract-and-run` แทนได้ |
| `The SUID sandbox helper binary was found, but is not configured correctly` | Ubuntu 24.04 ปิด unprivileged user namespace (AppArmor) ไว้ | ตั้งแต่ v0.4.3 ตัว AppImage เช็คเรื่องนี้แล้วใส่ `--no-sandbox` ให้เอง ถ้ายังเจอ เช่นตอนรันตัวที่แตกไฟล์ออกมาเอง ให้ใส่ `--no-sandbox` ต่อท้ายคำสั่ง |
| Environment Check มีข้อสีแดง | ขาด package ของ ROS | ดูว่าขาดอะไรด้วย `install.sh --check` แล้วรัน `install.sh` เพื่อลงเฉพาะข้อนั้น |
| กด Launch แล้วสถานะค้าง หรือ log ขึ้นว่า port ถูกใช้อยู่ | มีโปรแกรมอื่นหรือ process เก่าจับพอร์ต 3001 (map server) หรือ 9090 (rosbridge) ไว้ | ดูว่าใครจับพอร์ตอยู่ด้วย `ss -ltnp \| grep -E ':(3001\|9090) '` ปิดโปรแกรมนั้น แล้วเปิดแอปใหม่ |
| หน้าจอดำหรือกระตุกใน VM | VM ไม่มี 3D acceleration | เปิด 3D acceleration ในการตั้งค่า VM หรือเปิดแอปแบบ software rendering: `LIBGL_ALWAYS_SOFTWARE=1 ~/Applications/irish-amr-sim.AppImage --disable-gpu` |
| หุ่นขยับเองตอนเพื่อนขับ หรือเห็น topic ของเครื่องอื่น (ในห้องเรียน) | VM ต่อเน็ตแบบ Bridged อยู่ในวงแลนเดียวกัน ทำให้ ROS 2 ค้นเจอกันข้ามเครื่องเมื่อใช้ `ROS_DOMAIN_ID` เดียวกัน (ค่าเริ่มต้นคือ 0) | ตั้ง VM เป็น NAT (ค่าเริ่มต้นของ VirtualBox) หรือให้แต่ละคนเปิดแอปจาก terminal ด้วยเลขไม่ซ้ำกัน เช่น `ROS_DOMAIN_ID=17 ~/Applications/irish-amr-sim.AppImage` (เลือกเลขได้ 0–101 ตาม [ROS 2 docs](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Intermediate/About-Domain-ID.rst)) แอปจะส่งค่านี้ต่อให้ sim เอง ถ้าใช้ Jazzy ขึ้นไป จะใส่ `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` เพื่อจำกัดให้คุยกันแค่ในเครื่องตัวเองก็ได้ |
| `.deb`: กดอัปเดตแล้วขึ้น `Command pkexec exited with code 127` | **บั๊กที่ยังไม่ได้แก้**: แอปที่ updater เปิดใหม่ให้หลังอัปเดต จะอัปเดตรอบถัดไปไม่ผ่าน | โหลด `.deb` ตัวใหม่จาก Releases แล้ว `sudo apt install ./irish-amr-sim_*.deb` หรือย้ายไปใช้ AppImage ด้วย `install.sh` |
| AppImage อัปเดตไม่ผ่าน | ไฟล์อยู่ในโฟลเดอร์ที่ user เขียนไม่ได้ เช่น `/opt` หรือ `/usr/local/bin` | ย้ายไปไว้ใน home เช่น `~/Applications` (ที่เดียวกับที่ `install.sh` ใช้) |
| พิมพ์ `ros2` ใน terminal แล้วไม่รู้จักคำสั่ง | ยังไม่ได้ source ROS ใน shell นั้น | `source /opt/ros/<distro>/setup.bash` (จะใส่ไว้ใน `~/.bashrc` ก็ได้) แอปไม่ต้องใช้ขั้นนี้ เพราะ source ให้ sim เอง |

---

## ผลทดสอบ (v0.5.0)

| ทดสอบอะไร | ทดสอบยังไง | ผล |
| --- | --- | --- |
| Unit test ฝั่ง sim | pytest `amr_2dsim` รวม golden trace และการ parse URDF ทุกตัวที่ ship | 146/146 ✅ |
| Unit test ฝั่ง dashboard | vitest + eslint ซึ่ง CI `lint-and-test` รันทุก PR | 111/111 ✅ |
| ขับหุ่นทุกตัวในทุกแผนที่ | ผ่าน map server + rosbridge ด้วย HOME ใหม่: เดินหน้า, สไลด์ข้าง (mecanum), หมุน, อ่าน `/scan` | 6/6 ✅ |
| Nav2 ด้วย params เดิมของ `amr_navigation` | ในแผนที่ room สั่งไปจุด (3.0, −2.5) | tango / rhino / mecanum ถึงเป้า (SUCCEEDED) ใน 28 / 28 / 26 วินาที ✅ |
| อัปเดตจากในแอป (AppImage) | ลง rc.3 ด้วย `install.sh` → Check for updates → Update Now → Restart now (ใช้ feed ในเครื่อง) | แอปเปิดใหม่เป็น rc.4 และไฟล์ชื่อเดิมถูกแทนที่ ✅ |
| แอปบนเครื่องที่ไม่มี GPU | software GL (`LIBGL_ALWAYS_SOFTWARE=1 --disable-gpu`) ด้วย HOME ใหม่ | แสดงผลได้ ขับได้ ✅ |
| `install.sh` บน Ubuntu เปล่า | [`install-smoke.yml`](.github/workflows/install-smoke.yml): container Ubuntu 22.04 / 24.04 / 26.04 × amd64 / arm64 → `--yes` → `--check` → เปิด sim แล้วต้องได้ `/odom` | รันใน CI ทุกครั้งที่แก้ `install.sh` |
| ติดตั้ง `.deb` บน ROS สะอาด | [`release-smoke.yml`](.github/workflows/release-smoke.yml): 3 distro × 2 arch | รันอัตโนมัติทุกครั้งที่ออก release |

### ประสิทธิภาพของ sim

![CPU ของ sim stack ต่อหุ่น ในแผนที่ room และ office](docs/sim-cpu.svg)

| หุ่น | lidar ใน sim | CPU ใน room | CPU ใน office | RAM ของ sim node |
| --- | --- | --- | --- | --- |
| tango | 500 rays, 12 m | 21.1% (20.2–22.1) | 21.6% (21.0–22.3) | 77 MB |
| rhino | 3240 rays, 30 m | 25.2% (25.1–25.3) | 24.5% (24.3–24.7) | 77–79 MB |
| mecanum | 3240 rays, 30 m | 23.8% (23.6–24.0) | 23.6% (23.1–24.1) | 77–78 MB |

* **ทุกหุ่นในทุกแผนที่** ได้ `/odom` 20.0 Hz, `/scan` 10.0 Hz และ `/camera/image_raw` 10.0 Hz ตรงตามที่ตั้งไว้
* RAM รวมทั้ง stack ประมาณ 313 MB (sim node, rosbridge, rosapi, robot_state_publisher และ `ros2 launch`) ไม่รวมหน้าต่างของแอปเอง
* เวลาจากกด Launch จนได้ `/odom` ข้อความแรก: ครั้งแรกหลังเปิดเครื่องประมาณ 4.6 วินาที ครั้งต่อ ๆ ไป 2.5–3.0 วินาที
* **วัดยังไง:** i7-11800H (16 threads), Ubuntu 24.04, ROS 2 Jazzy วัดแค่ sim stack ที่แอปสั่งรัน ระหว่างที่ขับวงกลม
  (0.2 m/s, 0.3 rad/s) นาน 30 วินาทีต่อรอบ CPU คือ utime+stime จาก `/proc` ของทุก process ในกลุ่ม
  (100% = 1 core) วัด 2 รอบ ในวงเล็บคือค่าต่ำสุดถึงสูงสุด ถ้ารันใน VM ตัวเลขจะต่างไปตามเครื่อง

---

## เทียบกับ sim 2D ตัวอื่น

ตารางนี้อ้างจากเอกสารของแต่ละตัว (อ่านเมื่อ 2026-12-12) **ยังไม่ได้รันเทียบในเครื่องเดียวกัน** จึงไม่มีตัวเลขความเร็ว
ช่องที่เอกสารไม่ได้บอกใส่ไว้เป็น –

| | **IRiSH AMR Sim** | Stage ([stage_ros2](https://github.com/tuw-robotics/stage_ros2)) | Flatland ([branch `ros2`](https://github.com/avidbots/flatland/tree/ros2)) | turtlesim | Gazebo (gz sim, 3D ไว้เทียบ) |
| --- | --- | --- | --- | --- | --- |
| มิติ | 2D | 2.5D ([Stage](https://github.com/tuw-robotics/Stage)) | 2.5D | 2D (หน้าต่าง Qt) | 3D |
| วิธีติดตั้ง | AppImage / `.deb` ไฟล์เดียว + `install.sh` | build จาก source ด้วย colcon ([install](https://github.com/tuw-robotics/stage_ros2/blob/jazzy/res/install.md)) | build จาก source ด้วย colcon ([index.ros.org](https://index.ros.org/r/flatland/) มีแค่ ROS 1 noetic) | apt `ros-jazzy-turtlesim` (ตรวจในเครื่อง) | apt `ros-<distro>-ros-gz` ([docs](https://gazebosim.org/docs/latest/ros_installation/)) |
| ROS 2 ที่ระบุว่ารองรับ | Humble, Jazzy, Lyrical (ทดสอบใน CI) | branch `jazzy` และมีตัวอย่างบน Humble | Humble, Jazzy, Kilted, Lyrical, Rolling (dev container) | Jazzy (ตรวจในเครื่อง) | Humble ถึง Rolling (มีตารางจับคู่เวอร์ชัน) |
| 2D lidar | ✅ ตั้ง spec ของแต่ละหุ่นได้ใน URDF | ✅ laser rangefinder | ✅ lidar plugin | ❌ | ✅ `gpu_lidar` / `CpuLidar` ([sensors](https://gazebosim.org/docs/harmonic/sensors/)) |
| แบบการขับ | diff drive, Ackermann, mecanum, omni | Twist และ Ackermann | Diff Drive, Tricycle Drive ([docs](https://flatland-simulator.readthedocs.io/)) | Twist (หุ่นเต่า) | DiffDrive, AckermannSteering, MecanumDrive ([systems](https://gazebosim.org/api/sim/8/namespacegz_1_1sim_1_1systems.html)) |
| แผนที่ / world | JSON, import แผนที่ ROS (`.pgm` + `.yaml`) และวาดเองในแอปได้ | world file (เรียกตามชื่อ เช่น `cave`) | YAML + รูปแผนที่แบบ map_server | ไม่มีแผนที่ (พื้นเปล่า) | SDF |
| หน้าจอ | Dashboard ในแอป: launch, teleop, สร้างหุ่น/โลก, Topic Monitor | RViz | flatland_viz หรือ RViz | หน้าต่าง Qt | Gazebo Sim GUI |
| หลายหุ่นพร้อมกัน | ❌ (1 ตัวต่อ sim) | ✅ | spawn model ผ่าน ROS service | ✅ service `spawn` | – |

turtlesim: ตรวจจากในเครื่อง (`ros2 interface package turtlesim` มี `Spawn` แต่ไม่มี LaserScan, `turtlesim_node` ใช้ Qt5)
ส่วนช่องของ Gazebo อ้างเอกสาร Harmonic ซึ่งเป็นเวอร์ชันที่จับคู่กับ Jazzy
