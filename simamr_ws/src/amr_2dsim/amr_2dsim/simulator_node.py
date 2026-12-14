import rclpy
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from geometry_msgs.msg import Twist, TransformStamped
from sensor_msgs.msg import LaserScan, Imu, JointState, Image
from std_msgs.msg import String, Bool, Float64, Empty
from std_srvs.srv import Trigger
from rcl_interfaces.msg import SetParametersResult
from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster
from nav_msgs.msg import Odometry
import math
import time
import json
import secrets
import numpy as np
import xml.etree.ElementTree as ET
import logging

from amr_2dsim.actuators import (slew_steering, steering_backlash, drive_response, DRIVE_RESPONSE_KEYS,
                                 DelayLine, ackermann_yaw_rate, first_order_lag)

_DEFAULTS = {
    'kinematic_model': 'diff_drive',
    'wheel_base': 0.5,
    'axle_track': None,        # m, left to right; None = wheel_base (older robot files)
    'omni_wheel_count': 3,
    'robot_radius': 0.35,
    'laser_range_max': 30.0,   # m; RPLIDAR S2E, used when the URDF sets none
    'laser_num_rays': None,    # None = the node parameter (S2E 3240)
    'laser_rate_hz': None,     # None = the node parameter (S2E 10 Hz)
    'ticks_per_meter': 1000.0,
    'drive_axle_x': None,  # None = not declared in URDF (skip check)
    'max_steering_angle': math.radians(30.0),
    'geometry_type': 'circle',
    'creep_on_turn_mps': 0.3,
    'presteer_ms': 200,
    'no_creep_mode': False,
    # Actuator dynamics. A chassis can't change speed or steering angle
    # instantly; these bound how fast it approaches the commanded value.
    # <= 0 disables the limit (instant response — the historical behaviour).
    'max_linear_accel': 0.0,    # m/s^2  (matches Nav2 acc_lim_x)
    'max_angular_accel': 0.0,   # rad/s^2, diff-drive/omni yaw (matches Nav2 acc_lim_theta)
    'max_steering_rate': 0.0,   # rad/s, ackermann steering servo (URDF authors in deg/s)
    # rad/s^2, ackermann steering servo angular ACCELERATION (URDF authors in
    # deg/s^2). A hobby/bus servo is acceleration-limited as well as rate-
    # limited: small corrections never reach the peak rate. <= 0 = rate-only.
    'max_steering_accel': 0.0,
    # rad, play between the steering servo and the wheels (URDF authors in deg):
    # the wheels stay put until the servo has moved through it. <= 0 = rigid.
    'steering_backlash': 0.0,
    # rad, constant offset of the wheels from the servo, added after the play
    # (URDF authors in deg; + = left). 0 = wheels straight at servo 0.
    'steering_zero_offset': 0.0,
    # s, transport delay between the steering demand and the servo starting on it
    # (serial, MCU). The servo slews toward the demand of this long ago. 0 = none.
    'steering_latency': 0.0,
    # Wheel speed response (actuators.drive_response): how the speed the chassis
    # moves at follows the commanded one. Off unless drive_resp_g_fast or
    # drive_resp_g_slow is set (> 0); then the other four default to a quick,
    # unlimited response. Units m/s, s, m/s^2.
    'drive_resp_g_fast': 0.0,
    'drive_resp_tau_fast': 0.01,
    'drive_resp_g_slow': 0.0,
    'drive_resp_tau_slow': 1.0,
    'drive_resp_accel': 1e6,
    'drive_resp_decel': 1e6,
    # Gaussian range noise (metres) added to each /scan hit. <= 0 = ideal scan.
    'laser_noise_stddev': 0.0,
    # ---- Sim-fidelity knobs (FIDELITY_KEYS). Every one is per robot (its URDF's
    # <amr_sim_config>) and its default reproduces the ideal sim exactly: a URDF that
    # does not set a knob is not affected by it. Logged on their own "Sim fidelity
    # config:" line, so the "Loaded config from URDF" line stays byte-identical.
    #
    # Three kinds of motion are kept apart (see AmrSimulator.timer_callback):
    #   wheel motion  what the drive and the steering did: wheel speed v_w and the
    #                 kinematic yaw rate v_w*tan(delta)/L (Ackermann) or the wheels'
    #                 commanded w (diff-drive/omni). Encoders and /wheel/vel see this.
    #   true motion   what the chassis did: the wheel motion through slip, understeer
    #                 and the yaw-rate lag. Integrated into the TRUE pose, which /scan,
    #                 collision, the camera and /ground_truth/odom use.
    #   odometry      wheel odometry: the wheel motion times odom_*_scale plus white
    #                 noise, integrated into its own pose. /odom and the odom->base_link
    #                 TF report this. Equal to the true motion when every knob is off.
    #
    # Odometry (sensor side). Scale bias of what odometry reports per unit of wheel
    # motion (1.0 = exact) and white noise (std per 50 ms tick, m/s and rad/s) on the
    # twist it integrates, so the /odom pose drifts the way wheel odometry does.
    'odom_lin_scale': 1.0,
    'odom_yaw_scale': 1.0,
    'odom_lin_noise_std': 0.0,
    'odom_yaw_noise_std': 0.0,
    # IMU. /imu angular_velocity.z is 'command' (the /cmd_vel angular.z -- the ideal
    # sim's historical behaviour) or 'achieved' (the true yaw rate, what a gyro sees),
    # plus a constant bias (rad/s) and white noise (std per /imu message, rad/s).
    'imu_omega_source': 'command',
    'imu_gyro_noise_std': 0.0,
    'imu_gyro_bias': 0.0,
    # Wheel slip (true-motion side), fractions in [0, 1). slip_long: the chassis
    # travels (1 - slip_long) of the wheel speed, on the same path (the yaw rate scales
    # with it). slip_yaw: the path's curvature is (1 - slip_yaw) of the kinematic one.
    # Odometry still reports the pre-slip wheel motion, so it over-reads distance by
    # 1/(1 - slip_long) and yaw by 1/(1 - slip_yaw) -- ON TOP of odom_*_scale: the two
    # multiply, odom/true = odom_lin_scale / (1 - slip_long). Set one or the other
    # from a measured over-read, not both, or it is counted twice.
    'slip_long': 0.0,
    'slip_yaw': 0.0,
    # Mass / inertia proxies (the sim is kinematic: no forces, no tyre model).
    # understeer_gradient K_us (s^2/m = rad per m/s^2 of lateral acceleration,
    # Ackermann only): true curvature tan(delta) / (L + K_us * v^2), the steady-state
    # bicycle model with understeer. yaw_rate_tau (s): the true yaw rate follows its
    # target through a first-order lag (yaw inertia); an Ackermann chassis still
    # cannot yaw at standstill. 0 = kinematic.
    'understeer_gradient': 0.0,
    'yaw_rate_tau': 0.0,
    # s, transport delay between the speed command and the drive acting on it (serial,
    # MCU), applied after pre-steer/creep and before drive_resp/max_linear_accel --
    # the speed twin of steering_latency. 0 = none.
    'drive_latency': 0.0,
    # Seed of the noise generators (odom v, odom w, gyro: independent streams, so
    # enabling one noise knob does not change another's sequence). None (tag absent)
    # = a fresh seed per start; either way the seed used is logged.
    'noise_seed': None,
}

# (tag, check, rule): a value that fails the check is ignored with a warning.
_FIDELITY_FLOATS = (
    ('odom_lin_scale', lambda x: x > 0.0, '> 0'),
    ('odom_yaw_scale', lambda x: x > 0.0, '> 0'),
    ('odom_lin_noise_std', lambda x: x >= 0.0, '>= 0'),
    ('odom_yaw_noise_std', lambda x: x >= 0.0, '>= 0'),
    ('imu_gyro_noise_std', lambda x: x >= 0.0, '>= 0'),
    ('imu_gyro_bias', lambda x: True, 'finite'),
    ('slip_long', lambda x: 0.0 <= x < 1.0, 'in [0, 1)'),
    ('slip_yaw', lambda x: 0.0 <= x < 1.0, 'in [0, 1)'),
    ('understeer_gradient', lambda x: x >= 0.0, '>= 0'),
    ('yaw_rate_tau', lambda x: x >= 0.0, '>= 0'),
    ('drive_latency', lambda x: x >= 0.0, '>= 0'),
)
IMU_OMEGA_SOURCES = ('command', 'achieved')
FIDELITY_KEYS = tuple(k for k, _, _ in _FIDELITY_FLOATS) + ('imu_omega_source', 'noise_seed')


def _parse_fidelity(sim_cfg, cfg):
    """Read the sim-fidelity tags of <amr_sim_config> into cfg; bad values keep the default."""
    for tag, ok, rule in _FIDELITY_FLOATS:
        val = _get_float(sim_cfg, tag, cfg[tag], logging.warning)
        if math.isfinite(val) and ok(val):
            cfg[tag] = val
        else:
            logging.warning(f"amr_sim_config: <{tag}>{val}</{tag}> must be {rule}; "
                            f"using default {cfg[tag]}")
    src = sim_cfg.find('imu_omega_source')
    if src is not None and (src.text or '').strip():
        val = src.text.strip().lower()
        if val in IMU_OMEGA_SOURCES:
            cfg['imu_omega_source'] = val
        else:
            logging.warning(f"amr_sim_config: <imu_omega_source>{val}</imu_omega_source> must be "
                            f"one of {IMU_OMEGA_SOURCES}; using '{cfg['imu_omega_source']}'")
    seed = sim_cfg.find('noise_seed')
    if seed is not None and (seed.text or '').strip():
        try:
            val = int(seed.text.strip())
            if val < 0:
                raise ValueError('negative')
            cfg['noise_seed'] = val
        except ValueError as e:
            logging.warning(f"amr_sim_config: cannot parse <noise_seed>: {e} "
                            f"(a non-negative integer); using a fresh seed")


def fidelity_log_line(values, seed, seed_from_urdf):
    """The startup line that reports every sim-fidelity knob. Deliberately not part of the
    'Loaded config from URDF' line (a4_campaign_runs.sh config_ok greps the first such line)."""
    v = values
    return (f"Sim fidelity config: odom_lin_scale={v['odom_lin_scale']:g} "
            f"odom_yaw_scale={v['odom_yaw_scale']:g} "
            f"odom_lin_noise_std={v['odom_lin_noise_std']:g} "
            f"odom_yaw_noise_std={v['odom_yaw_noise_std']:g} "
            f"imu_omega_source={v['imu_omega_source']} "
            f"imu_gyro_noise_std={v['imu_gyro_noise_std']:g} "
            f"imu_gyro_bias={v['imu_gyro_bias']:g} "
            f"slip_long={v['slip_long']:g} slip_yaw={v['slip_yaw']:g} "
            f"understeer_gradient={v['understeer_gradient']:g} "
            f"yaw_rate_tau={v['yaw_rate_tau']:g}s drive_latency={v['drive_latency']:g}s "
            f"noise_seed={seed} ({'urdf' if seed_from_urdf else 'auto'})")

def _get_float(elem, tag, default, warn_cb=None):
    """Parse a single float field from XML element; return default on any error."""
    child = elem.find(tag)
    if child is None or not (child.text or '').strip():
        return default
    try:
        return float(child.text.strip())
    except (ValueError, AttributeError) as e:
        if warn_cb:
            warn_cb(f"amr_sim_config: cannot parse <{tag}>: {e}, using default {default}")
        return default

def parse_sim_config(urdf_path: str) -> dict:
    """Parse <amr_sim_config> from URDF; returns dict with defaults for missing/invalid fields."""
    cfg = dict(_DEFAULTS)
    try:
        root = ET.parse(urdf_path).getroot()
        sim_cfg = root.find('amr_sim_config')
        if sim_cfg is None:
            return cfg
        # kinematic_model (string)
        km = sim_cfg.find('kinematic_model')
        if km is not None and (km.text or '').strip():
            cfg['kinematic_model'] = km.text.strip()
        # geometry_type (string)
        gt = sim_cfg.find('geometry_type')
        if gt is not None and (gt.text or '').strip():
            cfg['geometry_type'] = gt.text.strip()
        # numeric fields — each isolated so one bad value doesn't block others
        for field in ('wheel_base', 'axle_track', 'robot_radius', 'laser_range_max', 'ticks_per_meter',
                      'creep_on_turn_mps', 'presteer_ms', 'max_linear_accel', 'max_angular_accel',
                      'laser_noise_stddev', 'steering_latency') + DRIVE_RESPONSE_KEYS:
            cfg[field] = _get_float(sim_cfg, field, cfg[field])
        
        _parse_fidelity(sim_cfg, cfg)

        cfg['omni_wheel_count'] = int(_get_float(sim_cfg, 'omni_wheel_count', cfg['omni_wheel_count']))

        # Per-robot lidar spec. Absent or <= 0 keeps the node parameter.
        rays = _get_float(sim_cfg, 'laser_num_rays', 0.0)
        cfg['laser_num_rays'] = int(rays) if rays >= 1 else None
        rate = _get_float(sim_cfg, 'laser_rate_hz', 0.0)
        cfg['laser_rate_hz'] = rate if rate > 0.0 else None

        no_creep = sim_cfg.find('no_creep_mode')
        if no_creep is not None and (no_creep.text or '').strip().lower() in ('true', '1', 'yes'):
            cfg['no_creep_mode'] = True
        # max_steering_angle is authored in DEGREES. Every other place that
        # touches this field already assumes degrees — the CreateRobotView
        # slider is labelled '°' and capped at 45, and DashboardView renders
        # `maxSteeringAngle * (Math.PI / 180)`. This parser used to read the
        # very same tag as radians, so one file meant 20° to the dashboard and
        # 20 rad to the simulator. Degrees wins; internally we stay in radians.
        msa = sim_cfg.find('max_steering_angle')
        if msa is not None and (msa.text or '').strip():
            try:
                deg = float(msa.text.strip())
            except ValueError as e:
                logging.warning(
                    f"amr_sim_config: cannot parse <max_steering_angle>: {e}, "
                    f"using default {math.degrees(cfg['max_steering_angle']):.1f} deg"
                )
            else:
                if 0.0 < deg < 1.6:
                    logging.warning(
                        f"amr_sim_config: <max_steering_angle>{deg}</max_steering_angle> "
                        f"is read as DEGREES ({deg} deg). A value this small looks like "
                        f"radians left over from the old convention — {deg} rad would be "
                        f"{math.degrees(deg):.1f} deg. Rewrite it in degrees if so."
                    )
                cfg['max_steering_angle'] = math.radians(deg)
        # max_steering_rate is authored in DEGREES/second, matching
        # max_steering_angle's unit; stored internally in rad/s.
        msr = sim_cfg.find('max_steering_rate')
        if msr is not None and (msr.text or '').strip():
            try:
                cfg['max_steering_rate'] = math.radians(float(msr.text.strip()))
            except ValueError as e:
                logging.warning(f"amr_sim_config: cannot parse <max_steering_rate>: {e}, ignoring")
        # max_steering_accel: DEGREES/second^2, same convention as the rate.
        msa_acc = sim_cfg.find('max_steering_accel')
        if msa_acc is not None and (msa_acc.text or '').strip():
            try:
                cfg['max_steering_accel'] = math.radians(float(msa_acc.text.strip()))
            except ValueError as e:
                logging.warning(f"amr_sim_config: cannot parse <max_steering_accel>: {e}, ignoring")
        # steering_backlash / steering_zero_offset: DEGREES, stored in radians.
        for tag in ('steering_backlash', 'steering_zero_offset'):
            el = sim_cfg.find(tag)
            if el is not None and (el.text or '').strip():
                try:
                    cfg[tag] = math.radians(float(el.text.strip()))
                except ValueError as e:
                    logging.warning(f"amr_sim_config: cannot parse <{tag}>: {e}, ignoring")
        # drive_axle_x: optional; keep None if absent (means "skip convention check")
        ax_elem = sim_cfg.find('drive_axle_x')
        if ax_elem is not None and (ax_elem.text or '').strip():
            try:
                cfg['drive_axle_x'] = float(ax_elem.text.strip())
            except ValueError:
                pass
    except Exception as e:
        logging.warning(f"parse_sim_config: failed to read '{urdf_path}': {e}")
    return cfg


def encoder_wheels(model, wheel_base, axle_track, omni_wheel_count):
    """
    Return one (a, b, c) per encoder wheel: it rolls at a * vx + b * vy + c * w.

    +x is forward, +y left, +w counter-clockwise. The order is left, right (diff
    drive, Ackermann); front-left, front-right, rear-left, rear-right (mecanum);
    counter-clockwise from the front (omni).
    """
    track = axle_track or wheel_base
    if model == 'ackermann':  # Rhino's rear axle is solid (firmware: setRPML = setRPMR)
        return [(1.0, 0.0, 0.0)] * 2
    if model == 'mecanum':  # rollers at 45 degrees
        k = (wheel_base + track) / 2.0
        return [(1.0, -1.0, -k), (1.0, 1.0, k), (1.0, 1.0, -k), (1.0, -1.0, k)]
    if model == 'omni':  # the wheel angles Create Robot draws
        angles = (45, 135, 225, 315) if omni_wheel_count == 4 else (0, 120, 240)
        return [(-math.sin(a), math.cos(a), track / 2.0) for a in map(math.radians, angles)]
    return [(1.0, 0.0, -track / 2.0), (1.0, 0.0, track / 2.0)]


def urdf_has_link(urdf_path: str, name: str) -> bool:
    """Say whether the URDF has a link called `name` (False if it cannot be read)."""
    try:
        return any(link.get('name') == name for link in ET.parse(urdf_path).getroot().findall('link'))
    except (OSError, ET.ParseError):
        return False


def parse_base_link_box(urdf_path: str):
    """Parse the base_link visual <box size="L W H"/> from URDF.

    Returns (length_x, width_y, offset_x, offset_y) or None if base_link has no
    box visual — the caller falls back to the circle footprint in that case.

    offset_x/offset_y are the box centre in the base_link frame, taken from the
    visual's <origin xyz="..."/>. They are frequently NOT zero and must not be
    dropped: an Ackermann robot whose base_link sits at the rear axle (the
    standard bicycle-model convention) carries its body well forward of the
    origin, so ignoring the origin silently shifts the entire collision
    footprint rearward by that offset — the footprint over-covers behind the
    robot and under-covers in front, which is exactly the direction that lets a
    front corner clip an obstacle the simulator reports as clear.

    Reuses the same box the dashboard already parses to draw the robot, so
    collision geometry matches what's rendered.
    """
    try:
        root = ET.parse(urdf_path).getroot()
        for link in root.findall('link'):
            if link.get('name') != 'base_link':
                continue
            visual = link.find('visual')
            if visual is None:
                return None
            box = visual.find('./geometry/box')
            if box is None or not box.get('size'):
                return None
            size = box.get('size').split()
            if len(size) < 2:
                return None
            offset_x = offset_y = 0.0
            origin = visual.find('origin')
            if origin is not None and origin.get('xyz'):
                xyz = origin.get('xyz').split()
                if len(xyz) >= 2:
                    try:
                        offset_x, offset_y = float(xyz[0]), float(xyz[1])
                    except ValueError:
                        logging.warning(
                            f"parse_base_link_box: cannot parse base_link visual "
                            f"origin xyz='{origin.get('xyz')}', assuming 0 0"
                        )
            return float(size[0]), float(size[1]), offset_x, offset_y
    except Exception as e:
        logging.warning(f"parse_base_link_box: failed to read '{urdf_path}': {e}")
    return None


def _check_drive_axle_convention(root: ET.Element, declared_axle_x, warn_cb, info_cb) -> None:
    """
    Verify that joints declared as drive wheels actually sit at declared_axle_x
    in the base_link frame.  Issues a WARNING (not an error) if they don't so
    that misconfigured robots are caught early without breaking the sim.

    Detection heuristic (covers standard ROS naming):
      - joint type="continuous" whose child link name contains 'wheel'
        AND (joint name or child name) contains 'front' OR 'drive'
      - Fallback: if <ros2_control> has <command_interface name="velocity">
        joints — those are the actuated wheels.
    ponytail: heuristic covers 95% of real robots; exotic naming needs explicit
              drive_axle_x tag. Upgrade: add a <drive_joints> tag to amr_sim_config.
    """
    if declared_axle_x is None:
        return  # user did not declare drive_axle_x → skip silently

    # Collect candidate drive joint names from ros2_control (most reliable)
    ros2_drive_joints = set()
    for rc in root.findall('ros2_control'):
        for joint in rc.findall('joint'):
            if joint.find('command_interface[@name="velocity"]') is not None:
                ros2_drive_joints.add(joint.get('name', ''))

    offenders = []
    for joint in root.findall('joint'):
        if joint.get('type') != 'continuous':
            continue
        jname = joint.get('name', '')
        child = joint.find('child')
        cname = child.get('link', '') if child is not None else ''

        # Is this a drive wheel? ros2_control list wins; fallback to name heuristic
        is_drive = (
            jname in ros2_drive_joints
            or (
                'wheel' in cname
                and ('front' in jname or 'drive' in jname or 'front' in cname)
            )
        )
        if not is_drive:
            continue

        origin = joint.find('origin')
        if origin is None or not origin.get('xyz'):
            continue
        xyz = origin.get('xyz').split()
        if len(xyz) < 1:
            continue
        actual_x = float(xyz[0])
        if abs(actual_x - declared_axle_x) > 1e-4:
            offenders.append((jname, actual_x))

    if offenders:
        for jname, ax in offenders:
            warn_cb(
                f"URDF convention violation: joint '{jname}' drive wheel is at "
                f"x={ax:.4f} in base_link frame, but <drive_axle_x> declares "
                f"x={declared_axle_x:.4f}.  ICC will be offset by "
                f"{ax - declared_axle_x:.4f} m — odometry will drift."
            )
    else:
        info_cb(
            f"Drive-axle convention OK: all drive wheels at x={declared_axle_x:.4f} "
            "(matches <drive_axle_x> declaration)."
        )

class AmrSimulator(Node):
    def __init__(self):
        super().__init__('amr_2sim')
        
        self.declare_parameter('map_file', '')
        self.declare_parameter('urdf_file', '')
        self.declare_parameter('initial_pose', [0.0, 0.0, 0.0])  # x, y, theta(rad)
        
        map_file_path = self.get_parameter('map_file').value
        urdf_file_path = self.get_parameter('urdf_file').value
        
        # Load kinematic config from URDF (or defaults if tag absent)
        self.laser_offset_x = 0.0
        self.laser_offset_y = 0.0
        self.laser_offset_yaw = 0.0
        self.laser_frame_id = 'laser_link'

        if urdf_file_path:
            cfg = parse_sim_config(urdf_file_path)
            self.kinematic_model = cfg['kinematic_model']
            self.wheel_base      = cfg['wheel_base']
            self.axle_track      = cfg['axle_track']
            self.omni_wheel_count = cfg['omni_wheel_count']
            self.robot_radius    = cfg['robot_radius']
            self.laser_range_max = cfg['laser_range_max']
            self._urdf_laser_num_rays = cfg['laser_num_rays']
            self._urdf_laser_rate_hz = cfg['laser_rate_hz']
            self.laser_noise_stddev = cfg['laser_noise_stddev']
            self.ticks_per_meter = cfg['ticks_per_meter']
            self.max_steering_angle = cfg['max_steering_angle']
            self.geometry_type   = cfg['geometry_type']
            self.creep_on_turn_mps = cfg['creep_on_turn_mps']
            self.presteer_ms     = cfg['presteer_ms']
            self.no_creep_mode   = cfg['no_creep_mode']
            self.max_linear_accel  = cfg['max_linear_accel']
            self.max_angular_accel = cfg['max_angular_accel']
            self.max_steering_rate = cfg['max_steering_rate']
            self.max_steering_accel = cfg['max_steering_accel']
            self.steering_backlash = cfg['steering_backlash']
            self.steering_zero_offset = cfg['steering_zero_offset']
            self.drive_resp = {k: cfg[k] for k in DRIVE_RESPONSE_KEYS}
            self.steering_latency = cfg['steering_latency']
            for k in FIDELITY_KEYS:
                setattr(self, k, cfg[k])
            self.declare_parameter('creep_on_turn_mps', self.creep_on_turn_mps)
            self.robot_length    = None
            self.robot_width     = None
            self.footprint_offset_x = 0.0
            self.footprint_offset_y = 0.0
            if self.geometry_type == 'rectangle':
                box = parse_base_link_box(urdf_file_path)
                if box is not None:
                    (self.robot_length, self.robot_width,
                     self.footprint_offset_x, self.footprint_offset_y) = box
                else:
                    self.get_logger().warning(
                        "geometry_type=rectangle but base_link has no <box size=.../> "
                        "visual — falling back to circle collision."
                    )
                    self.geometry_type = 'circle'
            self.get_logger().info(
                f"Loaded config from URDF: model={self.kinematic_model} "
                f"wheel_base={self.wheel_base} max_steer={math.degrees(self.max_steering_angle):.1f}° "
                f"geometry={self.geometry_type} "
                f"steer_backlash={math.degrees(self.steering_backlash):.2f}° "
                f"steer_zero_offset={math.degrees(self.steering_zero_offset):+.2f}° "
                f"drive_resp={'on ' + ','.join(f'{k[11:]}={v:g}' for k, v in self.drive_resp.items()) if self.drive_response_on() else 'off'} "
                f"steer_latency={self.steering_latency:g}s"
                + (f" ({self.robot_length}x{self.robot_width}"
                   f" @ offset {self.footprint_offset_x:+.3f},{self.footprint_offset_y:+.3f})"
                   if self.geometry_type == 'rectangle' else '')
            )
            # laser joint offset + drive-axle convention check
            try:
                root = ET.parse(urdf_file_path).getroot()
                for joint in root.findall('joint'):
                    child = joint.find('child')
                    if child is not None:
                        link_name = child.get('link', '')
                        if 'laser' in link_name or 'lidar' in link_name:
                            self.laser_frame_id = link_name
                            origin = joint.find('origin')
                            if origin is not None:
                                if origin.get('xyz'):
                                    xyz = origin.get('xyz').split()
                                    if len(xyz) >= 2:
                                        self.laser_offset_x = float(xyz[0])
                                        self.laser_offset_y = float(xyz[1])
                                if origin.get('rpy'):
                                    rpy = origin.get('rpy').split()
                                    if len(rpy) >= 3:
                                        self.laser_offset_yaw = float(rpy[2])
                            self.get_logger().info(
                                f"Loaded laser config: frame={self.laser_frame_id}, "
                                f"offset=({self.laser_offset_x}, {self.laser_offset_y}, yaw={self.laser_offset_yaw})"
                            )
                            break
                _check_drive_axle_convention(
                    root,
                    cfg['drive_axle_x'],
                    self.get_logger().warning,
                    self.get_logger().info,
                )
            except Exception as e:
                self.get_logger().error(f"Failed to load laser joint from URDF: {e}")
        else:
            self.kinematic_model = _DEFAULTS['kinematic_model']
            self.wheel_base      = _DEFAULTS['wheel_base']
            self.axle_track      = _DEFAULTS['axle_track']
            self.omni_wheel_count = _DEFAULTS['omni_wheel_count']
            self.robot_radius    = _DEFAULTS['robot_radius']
            self.laser_range_max = _DEFAULTS['laser_range_max']
            self._urdf_laser_num_rays = None
            self._urdf_laser_rate_hz = None
            self.laser_noise_stddev = _DEFAULTS['laser_noise_stddev']
            self.ticks_per_meter = _DEFAULTS['ticks_per_meter']
            self.max_steering_angle = _DEFAULTS['max_steering_angle']
            self.geometry_type   = _DEFAULTS['geometry_type']
            self.creep_on_turn_mps = _DEFAULTS['creep_on_turn_mps']
            self.presteer_ms     = _DEFAULTS['presteer_ms']
            self.no_creep_mode   = _DEFAULTS['no_creep_mode']
            self.max_linear_accel  = _DEFAULTS['max_linear_accel']
            self.max_angular_accel = _DEFAULTS['max_angular_accel']
            self.max_steering_rate = _DEFAULTS['max_steering_rate']
            self.max_steering_accel = _DEFAULTS['max_steering_accel']
            self.steering_backlash = _DEFAULTS['steering_backlash']
            self.steering_zero_offset = _DEFAULTS['steering_zero_offset']
            self.drive_resp = {k: _DEFAULTS[k] for k in DRIVE_RESPONSE_KEYS}
            self.steering_latency = _DEFAULTS['steering_latency']
            for k in FIDELITY_KEYS:
                setattr(self, k, _DEFAULTS[k])
            self.robot_length    = None
            self.robot_width     = None
            self.footprint_offset_x = 0.0
            self.footprint_offset_y = 0.0

        # Noise generators for the sim-fidelity knobs: one seed, three independent
        # streams (odom v, odom w, gyro). Nothing is drawn while a noise std is 0.
        self.noise_seed_from_urdf = self.noise_seed is not None
        if self.noise_seed is None:
            self.noise_seed = secrets.randbits(32)
        self._rng_odom_v, self._rng_odom_w, self._rng_gyro = (
            np.random.default_rng(s) for s in np.random.SeedSequence(self.noise_seed).spawn(3))
        self.get_logger().info(fidelity_log_line(
            {k: getattr(self, k) for k in FIDELITY_KEYS}, self.noise_seed, self.noise_seed_from_urdf))

        _ip = self.get_parameter('initial_pose').value
        self._initial_pose = (float(_ip[0]), float(_ip[1]), float(_ip[2]))
        self.pose = {'x': self._initial_pose[0],
                     'y': self._initial_pose[1],
                     'theta': self._initial_pose[2]}
        self.walls = []
        
        if map_file_path:
            try:
                with open(map_file_path, 'r') as f:
                    world_data = json.load(f)
                    for w in world_data.get('walls', []):
                        p1 = (float(w[0][0]), float(w[0][1]))
                        p2 = (float(w[1][0]), float(w[1][1]))
                        self.walls.append((p1, p2))
                self.get_logger().info(f"Loaded world map from: {map_file_path}")
            except Exception as e:
                self.get_logger().error(f"Failed to load map: {e}")
        
        if not self.walls:
            self.walls = [
                ((5.0, -5.0), (5.0, 5.0)),
                ((5.0, 5.0), (-5.0, 5.0)),
                ((-5.0, 5.0), (-5.0, -5.0)),
                ((-5.0, -5.0), (5.0, -5.0))
            ]

        # Convert walls to numpy arrays for vectorized raycasting
        self.wall_x3 = np.array([w[0][0] for w in self.walls])
        self.wall_y3 = np.array([w[0][1] for w in self.walls])
        self.wall_x4 = np.array([w[1][0] for w in self.walls])
        self.wall_y4 = np.array([w[1][1] for w in self.walls])
        # Pre-compute collision geometry (static walls — never changes)
        self._wall_dx = self.wall_x4 - self.wall_x3
        self._wall_dy = self.wall_y4 - self.wall_y3
        self._wall_len_sq = np.where(
            self._wall_dx**2 + self._wall_dy**2 > 0,
            self._wall_dx**2 + self._wall_dy**2,
            1.0  # avoid div/0 for degenerate walls
        )
        self._robot_radius_sq = 0.0  # set after robot_radius is loaded

        # Lidar geometry. Defaults describe the RPLIDAR S2E the real robot carries,
        # in Sensitivity mode over UDP, so that a scenario run in simulation and
        # the same scenario run on hardware present Nav2 with the same kind of
        # measurement rather than two very different ones.
        #
        # What the two used to produce, read off bags from 2026-08-29:
        #
        #                   simulator        RPLIDAR S2E
        #   points/scan     360              3240
        #   angular step    1.0 deg          0.111 deg
        #   angle range     0 .. 2pi         -pi .. +pi
        #   range_max       12 m             30 m
        #   rate            20 Hz            10 Hz
        #
        # range_max mattered most: on a 64 m map a simulated robot that cannot see
        # past 12 m builds a different global costmap from the real one, which is
        # not a difference between controllers. The angular step matters at
        # distance -- at 10 m, 1 deg leaves 17 cm between beams against a 5 cm
        # costmap cell, so the simulated obstacle layer marks a dashed wall where
        # the real one marks a solid one.
        #
        # Halving the rate to 10 Hz is not a concession to CPU, it is the S2E's
        # actual rate; it happens to offset most of the cost of 9x the rays.
        self.declare_parameter('laser_num_rays', 3240)
        self.declare_parameter('laser_angle_min', -math.pi)
        self.declare_parameter('laser_rate_hz', 10.0)
        # > 0 replaces the URDF's laser_range_max. Off by default: each robot's URDF
        # now carries its own lidar (rhino/mecanum: S2E 30 m; tango: RPLIDAR C1 12 m).
        self.declare_parameter('laser_range_max_override', 0.0)

        self.declare_parameter('enable_watchdog', False)
        self.declare_parameter('watchdog_timeout', 0.5)
        # Cache parameter values — updated via callback, not polled every tick
        self._watchdog_enabled = False
        self._watchdog_timeout = 0.5
        self.add_on_set_parameters_callback(self._on_params_changed)
        self._robot_radius_sq = self.robot_radius ** 2  # cache for vectorized collision
        if self.geometry_type == 'rectangle':
            self._half_length = self.robot_length / 2.0
            self._half_width = self.robot_width / 2.0
            # Box centre in the base_link frame (see parse_base_link_box).
            self._foot_ox = self.footprint_offset_x
            self._foot_oy = self.footprint_offset_y

        if self._is_collision(*self._initial_pose):
            self.get_logger().error(
                f"initial_pose {self._initial_pose} is inside a wall/obstacle — "
                "the robot will be unable to translate from this position. "
                "Check map_file and initial_pose for consistency."
            )

        self.cmd_vel = {'vx': 0.0, 'vy': 0.0, 'w': 0.0}
        # The TRUE motion: the velocity actually used to integrate this tick's pose,
        # AFTER the ackermann steering clamp and creep/pre-steer logic -- not the raw
        # /cmd_vel command, which nothing here guarantees is achievable. /odom reports
        # exactly this unless a sim-fidelity odometry/slip knob is on (odom_error_on);
        # /ground_truth/odom always does.
        self.achieved_vx = 0.0
        self.achieved_vy = 0.0
        self.achieved_w = 0.0
        # The wheels' own motion, before slip / understeer / yaw-rate lag: what the
        # encoders, /wheel/vel and wheel odometry see, and the state the acceleration
        # limits slew from. Equal to achieved_* while those knobs are off.
        self.wheel_vx = 0.0
        self.wheel_vy = 0.0
        self.wheel_w = 0.0
        # Wheel odometry's own pose and twist (/odom, odom->base_link). A copy of the
        # true pose and the achieved twist while odom_error_on() is False.
        self.odom_pose = {'x': self.pose['x'], 'y': self.pose['y'], 'theta': self.pose['theta']}
        self.odom_vx = 0.0
        self.odom_vy = 0.0
        self.odom_w = 0.0
        self.last_cmd_time = time.time()
        self.last_time = time.time()
        self.prev_dir = 0
        self.last_nonzero_dir = 0
        self.presteer_until = 0.0

        # Running tick count of each encoder wheel, in encoder_wheels() order.
        self.encoder_wheels = encoder_wheels(
            self.kinematic_model, self.wheel_base, self.axle_track, self.omni_wheel_count)
        self.wheel_pulses = [0.0] * len(self.encoder_wheels)
        # Resolved once. num_rays sets the array sizes below, so it cannot be a
        # live parameter without reallocating everything that depends on it.
        self.laser_num_rays = (self._urdf_laser_num_rays
                               or int(self.get_parameter('laser_num_rays').value))
        self.laser_angle_min = float(self.get_parameter('laser_angle_min').value)
        _rmax = float(self.get_parameter('laser_range_max_override').value)
        if _rmax > 0.0:
            self.laser_range_max = _rmax
        self._laser_angle_increment = (2.0 * math.pi) / self.laser_num_rays
        self._laser_angles = (self.laser_angle_min
                              + np.arange(self.laser_num_rays, dtype=np.float64)
                              * self._laser_angle_increment)

        # The scan publishes on a divisor of the physics tick rather than on its
        # own timer, so a scan is always in step with the pose it was taken from.
        _rate = self._urdf_laser_rate_hz or float(self.get_parameter('laser_rate_hz').value)
        self._scan_divisor = max(1, int(round((1.0 / 0.05) / _rate))) if _rate > 0 else 1
        self._scan_tick = 0
        self._scan_time = 0.05 * self._scan_divisor

        self._scan_intensities = [1.0] * self.laser_num_rays  # reused every tick
        self.get_logger().info(
            f"lidar: {self.laser_num_rays} rays, "
            f"{math.degrees(self._laser_angle_increment):.3f} deg step, "
            f"{self.laser_range_max:.1f} m, {1.0/self._scan_time:.1f} Hz")

        self.tf_broadcaster = TransformBroadcaster(self)
        # slam_toolbox and Nav2 look for base_footprint unless told otherwise. In 2D it
        # is the same point as base_link. It hangs below base_link, so odom -> base_link
        # stays as it is. A robot with its own base_footprint link keeps that one.
        self.static_tf_broadcaster = StaticTransformBroadcaster(self)
        if not urdf_has_link(urdf_file_path, 'base_footprint'):
            t = TransformStamped()
            t.header.stamp = self.get_clock().now().to_msg()
            t.header.frame_id = 'base_link'
            t.child_frame_id = 'base_footprint'
            t.transform.rotation.w = 1.0
            self.static_tf_broadcaster.sendTransform(t)

        self.odom_pub = self.create_publisher(Odometry, '/odom', 10)
        # The simulator's true pose and twist, in its world frame (= the map frame when
        # the Nav2 map is drawn from the same world, as in the thesis harness). Always
        # published; differs from /odom only when a sim-fidelity knob is on. For KPIs
        # that must not inherit the odometry error (CTE, jerk, path length).
        self.ground_truth_pub = self.create_publisher(Odometry, '/ground_truth/odom', 10)
        self.scan_pub = self.create_publisher(LaserScan, '/scan', 10)
        self.encoder_pub = self.create_publisher(String, '/wheel/encoder', 10)
        self.sub_cmd = self.create_subscription(Twist, '/cmd_vel', self.cmd_callback, 10)
        # Optional explicit steering channel (e.g. a joystick's steering
        # wheel/stick): a normalized fraction in [-1, 1] of max_steering_angle.
        # /cmd_vel's angular.z alone can't represent "wheel turned while
        # parked" -- yaw rate is meaningless at vx=0, so the ackermann branch
        # falls back to it, but /steering_cmd lets the visual/physical
        # steering angle track the input directly at any speed, moving or not.
        self.steering_cmd_sub = self.create_subscription(Float64, '/steering_cmd', self.steering_cmd_callback, 10)
        self._explicit_steer_fraction = None
        self._last_steering_cmd_time = 0.0
        self._steering_cmd_timeout = 0.5
        
        self.wheel_vel_pub = self.create_publisher(Twist, '/wheel/vel', 10)
        self.imu_pub = self.create_publisher(Imu, '/imu', 10)
        self.joint_pub = self.create_publisher(JointState, '/joint_states', 10)
        self.camera_pub = self.create_publisher(Image, '/camera/image_raw', 10)
        self.current_steering_angle = 0.0
        self.current_steering_rate = 0.0  # rad/s, servo angular velocity (accel-limited model)
        self.wheel_steering_angle = 0.0   # rad, where the play leaves the wheels (before the offset)
        self.drive_state = (0.0, 0.0, 0.0)  # (smoothed command, slow part, achieved v), drive_response
        self.steer_delay = DelayLine()      # steering demand -> servo, steering_latency
        self.drive_delay = DelayLine(initial=(0.0, 0.0, 0.0))  # speed command -> drive, drive_latency
        self.target_steering_angle = 0.0  # rad, what the servo is slewing toward

        # Camera simulation configuration (320x240 @ 10 Hz)
        self._camera_width = 320
        self._camera_height = 240
        self._camera_fov_rad = math.radians(70.0)
        self._camera_divisor = 2  # 10 Hz on 0.05s physics timer
        self._camera_tick = 0

        self.effect_active = False
        self.effect_pub = self.create_publisher(Bool, '/effect_active', 10)
        self.collision_pub = self.create_publisher(Bool, '/collision', 10)
        self.actuate_srv = self.create_service(Trigger, '/actuate_effect', self.actuate_callback)
        self.reset_pose_srv = self.create_service(Trigger, '/reset_pose', self.reset_pose_callback)
        self.reset_pose_sub = self.create_subscription(Empty, '/reset_pose', self.reset_pose_topic_callback, 10)
        self.camera_shutter_sub = self.create_subscription(Empty, '/camera/shutter', self.camera_shutter_callback, 10)
        # No /initialpose here: on a real robot it only tells the localization where the
        # robot is. To move the sim robot, set `initial_pose` and call /reset_pose.
        self.effect_timer = None

        self.timer = self.create_timer(0.05, self.timer_callback)
        
    def _on_params_changed(self, params):
        for p in params:
            if p.name == 'enable_watchdog':
                self._watchdog_enabled = bool(p.value)
            elif p.name == 'watchdog_timeout':
                self._watchdog_timeout = float(p.value)
            elif p.name == 'initial_pose':  # where the next /reset_pose puts the robot
                if len(p.value) != 3:
                    return SetParametersResult(successful=False, reason='initial_pose is [x, y, yaw]')
                self._initial_pose = tuple(float(v) for v in p.value)
            elif p.name == 'creep_on_turn_mps':
                self.creep_on_turn_mps = float(p.value)
                # Auto-toggle no_creep_mode based on creep value so joystick L3 button works perfectly
                self.no_creep_mode = (self.creep_on_turn_mps < 0.01)
                self.get_logger().info(f"Updated creep_on_turn_mps to {self.creep_on_turn_mps} (no_creep_mode: {self.no_creep_mode})")
        return SetParametersResult(successful=True)

    def actuate_callback(self, request, response):
        self.get_logger().info("Actuator effect triggered!")
        self.effect_active = True  # /effect_active carries it, every tick
        if self.effect_timer is not None:
            self.effect_timer.cancel()
        self.effect_timer = self.create_timer(3.0, self.effect_timer_callback)
        response.success = True
        response.message = "Effect triggered"
        return response

    def _reset_robot_state(self):
        target_x, target_y, target_theta = self._initial_pose

        self.pose = {'x': target_x, 'y': target_y, 'theta': target_theta, 'vx': 0.0, 'vy': 0.0, 'w': 0.0}
        self.cmd_vel = {'vx': 0.0, 'vy': 0.0, 'w': 0.0}
        self.achieved_vx = 0.0
        self.achieved_vy = 0.0
        self.achieved_w = 0.0
        self.wheel_vx = 0.0
        self.wheel_vy = 0.0
        self.wheel_w = 0.0
        # Odometry restarts at the new pose: the sim's odom frame is its world frame
        # at every (re)start, as before.
        self.odom_pose = {'x': target_x, 'y': target_y, 'theta': target_theta}
        self.odom_vx = 0.0
        self.odom_vy = 0.0
        self.odom_w = 0.0
        self.wheel_pulses = [0.0] * len(self.encoder_wheels)
        self.current_steering_angle = 0.0
        self.target_steering_angle = 0.0
        self.current_steering_rate = 0.0
        self.wheel_steering_angle = 0.0
        self.drive_state = (0.0, 0.0, 0.0)
        self.steer_delay = DelayLine()
        self.drive_delay = DelayLine(initial=(0.0, 0.0, 0.0))
        self.last_time = time.time()
        self.prev_dir = 0
        self.last_nonzero_dir = 0
        self.presteer_until = 0.0

        self.publish_encoder()  # zeros, to clear old data

        self.get_logger().info(f"Robot state completely reset to pose: ({target_x:.3f}, {target_y:.3f}, {target_theta:.3f}).")

    def reset_pose_callback(self, request, response):
        self._reset_robot_state()
        response.success = True
        response.message = "Simulation state reset successfully"
        return response

    def reset_pose_topic_callback(self, msg):
        self._reset_robot_state()

    def camera_shutter_callback(self, msg):
        self.get_logger().info("Camera shutter received on /camera/shutter -> publishing /camera/image_raw")
        self.publish_camera()

    def effect_timer_callback(self):
        self.effect_active = False
        if self.effect_timer:
            self.effect_timer.cancel()
            self.effect_timer = None
        
    def cmd_callback(self, msg):
        self.last_cmd_time = time.time()
        self.cmd_vel['vx'] = msg.linear.x
        self.cmd_vel['vy'] = msg.linear.y
        self.cmd_vel['w'] = msg.angular.z

    def drive_response_on(self):
        return self.drive_resp['drive_resp_g_fast'] > 0.0 or self.drive_resp['drive_resp_g_slow'] > 0.0

    def true_motion_on(self):
        """True while a knob makes the chassis move differently from its wheels."""
        return (self.slip_long > 0.0 or self.slip_yaw > 0.0
                or self.understeer_gradient > 0.0 or self.yaw_rate_tau > 0.0)

    def odom_error_on(self):
        """True while /odom can differ from the true motion (it is integrated on its own)."""
        return (self.true_motion_on()
                or self.odom_lin_scale != 1.0 or self.odom_yaw_scale != 1.0
                or self.odom_lin_noise_std > 0.0 or self.odom_yaw_noise_std > 0.0)

    def _true_motion(self, vx, vy, w, dt):
        """The chassis motion from the wheel motion (vx, vy, w): slip, understeer, yaw lag.

        slip_long scales the speed and keeps the path (the yaw rate scales with it);
        slip_yaw scales the curvature; understeer_gradient (Ackermann) replaces L by
        L + K_us v^2 at the TRUE speed; yaw_rate_tau lags the result (an Ackermann chassis
        still has no yaw rate at standstill).
        """
        keep = 1.0 - self.slip_long
        vx, vy = vx * keep, vy * keep
        if self.kinematic_model == 'ackermann':
            w = ackermann_yaw_rate(vx, self.wheel_angle(), self.wheel_base, self.understeer_gradient)
        else:
            w = w * keep
        w = w * (1.0 - self.slip_yaw)
        if self.yaw_rate_tau > 0.0:
            if self.kinematic_model == 'ackermann' and abs(vx) < 1e-4:
                w = 0.0
            else:
                w = first_order_lag(self.achieved_w, w, dt, self.yaw_rate_tau)
        return vx, vy, w

    def _odom_twist(self):
        """What wheel odometry reports: the wheel motion times odom_*_scale, plus noise."""
        vx = self.wheel_vx * self.odom_lin_scale
        vy = self.wheel_vy * self.odom_lin_scale
        w = self.wheel_w * self.odom_yaw_scale
        if self.odom_lin_noise_std > 0.0:
            vx += self._rng_odom_v.normal(0.0, self.odom_lin_noise_std)
            if self.kinematic_model not in ('diff_drive', 'ackermann'):
                vy += self._rng_odom_v.normal(0.0, self.odom_lin_noise_std)
        if self.odom_yaw_noise_std > 0.0:
            w += self._rng_odom_w.normal(0.0, self.odom_yaw_noise_std)
        return float(vx), float(vy), float(w)

    def _update_odometry(self, dt):
        """Advance /odom: its own midpoint integration of the odometry twist when an
        odometry/slip knob is on (no collision -- the wheels keep counting against a
        wall), else a copy of the true pose and twist (the ideal sim, unchanged)."""
        if not self.odom_error_on():
            self.odom_pose = {'x': self.pose['x'], 'y': self.pose['y'], 'theta': self.pose['theta']}
            self.odom_vx, self.odom_vy, self.odom_w = self.achieved_vx, self.achieved_vy, self.achieved_w
            return
        vx, vy, w = self._odom_twist()
        p = self.odom_pose
        mid_theta = p['theta'] + (w * dt / 2.0)
        p['x'] += (vx * math.cos(mid_theta) - vy * math.sin(mid_theta)) * dt
        p['y'] += (vx * math.sin(mid_theta) + vy * math.cos(mid_theta)) * dt
        p['theta'] += w * dt
        self.odom_vx, self.odom_vy, self.odom_w = vx, vy, w

    def wheel_angle(self):
        """Bicycle angle of the wheels: the servo angle through the play, plus the offset."""
        return self.wheel_steering_angle + self.steering_zero_offset

    def _slew_steering_accel_limited(self, target, dt):
        """Servo limited in angular acceleration AND rate -- see actuators.slew_steering."""
        self.current_steering_angle, self.current_steering_rate = slew_steering(
            self.current_steering_angle, self.current_steering_rate, target, dt,
            self.max_steering_accel, self.max_steering_rate)

    def _kinematic_steer_target(self, v, w):
        """Steering target (rad) for a commanded (v, w) -- port of
        rhino_interface base_controller.cpp kinematic_steer_deg().

        |v| > 0.01: bicycle model atan(L*w/v) with the SIGNED v, so reversing
        under the same yaw-rate demand asks for the opposite angle. At or
        below 0.01 the angle is undefined (division by v): full lock in the
        direction of w, 0 if w == 0. Clamped to +/- max_steering_angle.

        no_creep_mode keeps the sim's teleop convention (abs(v): the wheel
        does not flip in reverse); the robot's /cmd_vel path has no such mode.
        """
        if abs(v) > 0.01:
            denom = abs(v) if self.no_creep_mode else v
            delta = math.atan((w * self.wheel_base) / denom)
        else:
            delta = self.max_steering_angle if w > 0.0 else (-self.max_steering_angle if w < 0.0 else 0.0)
        return max(-self.max_steering_angle, min(self.max_steering_angle, delta))

    def steering_cmd_callback(self, msg):
        self._explicit_steer_fraction = max(-1.0, min(1.0, msg.data))
        self._last_steering_cmd_time = time.time()

    def timer_callback(self):
        current_time = time.time()
        dt = current_time - self.last_time
        
        if dt <= 0:
            dt = 0.05
            
        self.last_time = current_time

        if self._watchdog_enabled and (current_time - self.last_cmd_time > self._watchdog_timeout):
            vx, vy, w = 0.0, 0.0, 0.0
        else:
            vx = self.cmd_vel['vx']
            vy = self.cmd_vel['vy']
            w = self.cmd_vel['w']

        # Determine robot velocities based on kinematic model
        if self.kinematic_model == 'diff_drive':
            vy = 0.0 # Diff drive cannot move sideways
        elif self.kinematic_model == 'ackermann':
            vy = 0.0 # Car cannot move sideways

            # The steering target comes from the COMMANDED (signed) v and w,
            # captured here before pre-steer/creep rewrite vx -- exactly like
            # rhino_interface base_controller.cpp, which decides the angle in
            # cmd_vel_callback (kinematic_steer_deg(target_v_, target_w_)) and
            # sends it unchanged while the pre-steer hold zeroes DYNV. Deriving
            # it from the held vx (0) instead meant full lock by sign(w) at
            # every cusp: reversing with w > 0 swung the servo to the WRONG
            # side for presteer_ms, then back.
            cmd_v, cmd_w = vx, w

            # --- PRE-STEER AND CREEP LOGIC ---
            v_dir = 0
            if vx > 0.01:
                v_dir = 1
            elif vx <= -0.01:
                v_dir = -1
                
            if v_dir != 0:
                self.last_nonzero_dir = v_dir
                
            dir_flipped = (self.prev_dir == 1 and v_dir == -1) or (self.prev_dir == -1 and v_dir == 1)
            if dir_flipped:
                self.presteer_until = current_time + (self.presteer_ms / 1000.0)
            self.prev_dir = v_dir
            
            out_v = vx
            if current_time < self.presteer_until:
                out_v = 0.0
                
            if abs(w) > 0.01 and abs(out_v) < 0.01 and not self.no_creep_mode:
                creep = self.creep_on_turn_mps
                out_v = -creep if self.last_nonzero_dir == -1 else creep
                
            vx = out_v
            # ---------------------------------

            has_explicit_steer = (
                self._explicit_steer_fraction is not None
                and (current_time - self._last_steering_cmd_time) < self._steering_cmd_timeout
            )
            # Each branch resolves a *target* steering angle `delta`; the
            # servo slew and the achieved yaw rate are applied once, below.
            if has_explicit_steer:
                # Steering wheel/stick position drives the angle directly,
                # like a real car -- turning it while parked still moves the
                # front wheels, it just doesn't rotate the chassis until vx != 0.
                delta = self._explicit_steer_fraction * self.max_steering_angle
                delta = max(-self.max_steering_angle, min(self.max_steering_angle, delta))
            else:
                delta = self._kinematic_steer_target(cmd_v, cmd_w)
            # The servo slews toward this; kept for tests / introspection.
            self.target_steering_angle = delta

        # Drive transport delay: the drive starts on the speed command of drive_latency
        # ago (serial, MCU) -- after pre-steer/creep, which base_controller decides on
        # the PC side, like steering_latency for the servo. 0 = none.
        if self.drive_latency > 0.0:
            vx, vy, w = self.drive_delay.update(current_time, (vx, vy, w), self.drive_latency)

        # --- ACTUATOR DYNAMICS ---
        # Above resolved the velocity / steering the chassis was *commanded*.
        # A physical chassis only approaches that over time -- slew the
        # integrated quantities toward it at the configured limits. A limit
        # <= 0 keeps the historical instant response.
        if self.drive_response_on():
            d = self.drive_resp
            self.drive_state = drive_response(
                self.drive_state, vx, dt, d['drive_resp_g_fast'], d['drive_resp_tau_fast'],
                d['drive_resp_g_slow'], d['drive_resp_tau_slow'], d['drive_resp_accel'],
                d['drive_resp_decel'])
            vx = self.drive_state[2]
        if self.max_linear_accel > 0.0:
            dv = self.max_linear_accel * dt
            vx = self.wheel_vx + max(-dv, min(dv, vx - self.wheel_vx))
            vy = self.wheel_vy + max(-dv, min(dv, vy - self.wheel_vy))

        if self.kinematic_model == 'ackermann':
            # Steering servo slews toward the demanded angle; the achieved yaw
            # rate then follows the ACTUAL wheel angle and the (rate-limited)
            # forward speed -- never the raw demand. The servo starts on the
            # demand steering_latency later (transport delay, DelayLine).
            delta = self.steer_delay.update(current_time, delta, self.steering_latency)
            if self.max_steering_accel > 0.0:
                self._slew_steering_accel_limited(delta, dt)
            elif self.max_steering_rate > 0.0:
                dd = self.max_steering_rate * dt
                self.current_steering_angle += max(-dd, min(dd, delta - self.current_steering_angle))
                self.current_steering_rate = 0.0
            else:
                self.current_steering_angle = delta
                self.current_steering_rate = 0.0
            # The wheels follow the servo through the linkage's play, then the
            # offset; with both 0 this is the servo angle, as before.
            self.wheel_steering_angle = steering_backlash(
                self.wheel_steering_angle, self.current_steering_angle, self.steering_backlash)
            # Kinematic yaw rate from the wheels: v * tan(delta) / L.
            w = ackermann_yaw_rate(vx, self.wheel_angle(), self.wheel_base)
        elif self.max_angular_accel > 0.0:
            dw = self.max_angular_accel * dt
            w = self.wheel_w + max(-dw, min(dw, w - self.wheel_w))

        # What the wheels did: encoders, /wheel/vel and wheel odometry see this.
        self.wheel_vx = vx
        self.wheel_vy = vy
        self.wheel_w = w
        # What the chassis did (slip, understeer, yaw lag; the wheel motion while all
        # are off). This is what gets integrated below and what /ground_truth/odom reports.
        if self.true_motion_on():
            vx, vy, w = self._true_motion(vx, vy, w, dt)
        self.achieved_vx = vx
        self.achieved_vy = vy
        self.achieved_w = w

        # Integrate Position (Global Frame) ด้วยสมการ Midpoint 
        mid_theta = self.pose['theta'] + (w * dt / 2.0)
        new_theta = self.pose['theta'] + (w * dt)
        
        # Rotate local vx, vy to global frame (ใช้มุมค่ากลางเพื่อความแม่นยำตอนเข้าโค้ง)
        v_global_x = vx * math.cos(mid_theta) - vy * math.sin(mid_theta)
        v_global_y = vx * math.sin(mid_theta) + vy * math.cos(mid_theta)

        new_x = self.pose['x'] + (v_global_x * dt)
        new_y = self.pose['y'] + (v_global_y * dt)

        # Orientation is resolved for this tick regardless of whether the
        # translation gets blocked below, so all collision candidates use
        # new_theta for the (rectangle) footprint check.
        if not self._is_collision(new_x, new_y, new_theta):
            self.pose['x'] = new_x
            self.pose['y'] = new_y
            collided = False
        else:
            # Try sliding along X or Y
            if not self._is_collision(new_x, self.pose['y'], new_theta):
                self.pose['x'] = new_x
                self.get_logger().warn("Collision! Sliding along X.", throttle_duration_sec=1.0)
                collided = True
            elif not self._is_collision(self.pose['x'], new_y, new_theta):
                self.pose['y'] = new_y
                self.get_logger().warn("Collision! Sliding along Y.", throttle_duration_sec=1.0)
                collided = True
            else:
                self.get_logger().warn("Collision Detected! Stopped translation.", throttle_duration_sec=1.0)
                collided = True

        self.pose['theta'] = new_theta
        self._update_odometry(dt)

        # Encoders count each wheel's own rolling, before any slip.
        ticks = [(a * self.wheel_vx + b * self.wheel_vy + c * self.wheel_w) * dt * self.ticks_per_meter
                 for a, b, c in self.encoder_wheels]
        self.wheel_pulses = [p + t for p, t in zip(self.wheel_pulses, ticks)]

        self.stamp = self.get_clock().now().to_msg()

        self.publish_tf()
        # Scan and camera at sensor rates
        self._scan_tick += 1
        if self._scan_tick >= self._scan_divisor:
            self._scan_tick = 0
            self.publish_scan()

        self._camera_tick += 1
        if self._camera_tick >= self._camera_divisor:
            self._camera_tick = 0
            self.publish_camera()

        self.publish_odom()
        self.publish_ground_truth()
        self.publish_collision(collided)
        self.effect_pub.publish(Bool(data=self.effect_active))

        self.publish_encoder()
        self.publish_wheel_vel(ticks, dt)
        self.publish_imu()
        self.publish_joint_states()

    def publish_collision(self, collided: bool):
        msg = Bool()
        msg.data = bool(collided)
        self.collision_pub.publish(msg)

    def publish_joint_states(self):
        js = JointState()
        js.header.stamp = self.stamp
        if self.kinematic_model == 'ackermann':
            js.name = ['virtual_wheel_fl', 'virtual_wheel_fr']
            js.position = [float(self.wheel_angle()), float(self.wheel_angle())]
        self.joint_pub.publish(js)


    def publish_encoder(self):
        msg = String()
        msg.data = 'ENC:' + ','.join(str(int(p)) for p in self.wheel_pulses)
        self.encoder_pub.publish(msg)

    def publish_wheel_vel(self, ticks, dt):
        """The chassis speed the encoders give, as a driver on the robot works it out."""
        msg = Twist()
        if len(ticks) == 2:
            left, right = (t / (self.ticks_per_meter * dt) for t in ticks)
            msg.linear.x = (right + left) / 2.0
            msg.angular.z = (right - left) / (self.axle_track or self.wheel_base)
        else:  # three or four wheels also see the sideways speed
            msg.linear.x, msg.linear.y, msg.angular.z = self.wheel_vx, self.wheel_vy, self.wheel_w
        self.wheel_vel_pub.publish(msg)

    def publish_imu(self):
        msg = Imu()
        msg.header.stamp = self.stamp
        msg.header.frame_id = 'base_link'
        
        msg.orientation.z = math.sin(self.pose['theta'] / 2.0)
        msg.orientation.w = math.cos(self.pose['theta'] / 2.0)
        
        # 'command' (default): the /cmd_vel yaw rate, the ideal sim's historical value.
        # 'achieved': the true yaw rate, what a gyro on the chassis measures.
        if self.imu_omega_source == 'achieved':
            gz = self.achieved_w
        else:
            gz = self.cmd_vel['w']
        if self.imu_gyro_bias != 0.0:
            gz = gz + self.imu_gyro_bias
        if self.imu_gyro_noise_std > 0.0:
            gz = gz + self._rng_gyro.normal(0.0, self.imu_gyro_noise_std)
        msg.angular_velocity.z = float(gz)
        
        msg.linear_acceleration.x = 0.0
        msg.linear_acceleration.y = 0.0
        msg.linear_acceleration.z = 9.81
        
        msg.orientation_covariance[0] = -1.0 
        msg.angular_velocity_covariance[0] = 0.0001
        msg.linear_acceleration_covariance[0] = 0.0001
        
        self.imu_pub.publish(msg)

    def publish_tf(self):
        t = TransformStamped()
        t.header.stamp = self.stamp
        t.header.frame_id = 'odom'
        t.child_frame_id = 'base_link'
        # odom -> base_link is wheel odometry, the same pose /odom reports (the true pose
        # while every sim-fidelity knob is off). The localiser (AMCL in the thesis
        # harness) supplies map -> odom from the scans, which come from the TRUE pose.
        p = self.odom_pose
        t.transform.translation.x = p['x']
        t.transform.translation.y = p['y']
        t.transform.translation.z = 0.0
        t.transform.rotation.z = math.sin(p['theta'] / 2.0)
        t.transform.rotation.w = math.cos(p['theta'] / 2.0)
        self.tf_broadcaster.sendTransform(t)

    def publish_scan(self):
        scan = LaserScan()
        scan.header.stamp = self.stamp
        scan.header.frame_id = self.laser_frame_id
        scan.angle_min = self.laser_angle_min
        scan.angle_max = self.laser_angle_min + 2 * math.pi
        scan.angle_increment = self._laser_angle_increment
        scan.range_min = 0.05
        scan.range_max = self.laser_range_max
        scan.scan_time = self._scan_time
        scan.time_increment = self._scan_time / self.laser_num_rays
        
        # ponytail: dynamic laser offset based on URDF to fix map swinging
        lx = self.pose['x'] + self.laser_offset_x * math.cos(self.pose['theta']) - self.laser_offset_y * math.sin(self.pose['theta'])
        ly = self.pose['y'] + self.laser_offset_x * math.sin(self.pose['theta']) + self.laser_offset_y * math.cos(self.pose['theta'])

        # Fully vectorized: batch all rays × all walls in one numpy op.
        # angles shape: (R,)  walls shape: (N,)  result: (R, N)
        # The per-ray offsets are precomputed; only the robot's heading changes.
        angles = self.pose['theta'] + self.laser_offset_yaw + self._laser_angles
        dx = scan.range_max * np.cos(angles)  # (R,)
        dy = scan.range_max * np.sin(angles)  # (R,)

        dwy = self.wall_y4 - self.wall_y3   # (N,)
        dwx = self.wall_x4 - self.wall_x3   # (N,)
        # den[i,j] = dx[i]*dwy[j] - dy[i]*dwx[j]
        den = dx[:, None] * dwy - dy[:, None] * dwx  # (R, N)

        wx3_lx = self.wall_x3 - lx  # (N,)
        wy3_ly = self.wall_y3 - ly  # (N,)

        t_all = np.where(
            np.abs(den) > 1e-9,
            (wx3_lx * dwy - wy3_ly * dwx) / np.where(np.abs(den) > 1e-9, den, 1.0),
            np.inf
        )  # (R, N)
        u_all = np.where(
            np.abs(den) > 1e-9,
            (wx3_lx * dy[:, None] - wy3_ly * dx[:, None]) / np.where(np.abs(den) > 1e-9, den, 1.0),
            np.inf
        )  # (R, N)

        hit = (t_all >= 0.0) & (t_all <= 1.0) & (u_all >= 0.0) & (u_all <= 1.0)
        t_all[~hit] = np.inf

        t_min = np.min(t_all, axis=1)  # (R,)
        distances = np.where(np.isinf(t_min), scan.range_max, t_min * scan.range_max)

        # Sensor noise: a real 2D lidar's range readings carry Gaussian error.
        # Only perturb actual hits -- a max-range "no return" is the absence of
        # a measurement, not a noisy one. laser_noise_stddev <= 0 keeps the
        # scan ideal (unchanged behaviour).
        if self.laser_noise_stddev > 0.0:
            noisy = distances + np.random.normal(0.0, self.laser_noise_stddev, distances.shape)
            np.clip(noisy, scan.range_min, scan.range_max, out=noisy)
            distances = np.where(np.isinf(t_min), distances, noisy)

        scan.ranges = distances.tolist()
        scan.intensities = self._scan_intensities
        self.scan_pub.publish(scan)

    def _render_camera_image(self):
        w = self._camera_width
        h = self._camera_height
        fov = self._camera_fov_rad
        half_fov = fov / 2.0

        # Angles for each vertical column in the camera FOV:
        # col 0 (image left) corresponds to +half_fov (robot left),
        # col W-1 (image right) corresponds to -half_fov (robot right)
        rel_angles = np.linspace(half_fov, -half_fov, w, dtype=np.float64)
        angles = self.pose['theta'] + rel_angles
        max_r = 25.0

        dx = max_r * np.cos(angles)
        dy = max_r * np.sin(angles)

        dwy = self.wall_y4 - self.wall_y3
        dwx = self.wall_x4 - self.wall_x3
        den = dx[:, None] * dwy - dy[:, None] * dwx

        wx3_lx = self.wall_x3 - self.pose['x']
        wy3_ly = self.wall_y3 - self.pose['y']

        safe_den = np.where(np.abs(den) > 1e-9, den, 1.0)
        t_all = np.where(np.abs(den) > 1e-9, (wx3_lx * dwy - wy3_ly * dwx) / safe_den, np.inf)
        u_all = np.where(np.abs(den) > 1e-9, (wx3_lx * dy[:, None] - wy3_ly * dx[:, None]) / safe_den, np.inf)

        hit = (t_all >= 0.0) & (t_all <= 1.0) & (u_all >= 0.0) & (u_all <= 1.0)
        t_all[~hit] = np.inf

        t_min = np.min(t_all, axis=1)
        dist = np.where(np.isinf(t_min), max_r, t_min * max_r)

        # Correct perspective fisheye distortion
        proj_dist = dist * np.cos(rel_angles)
        proj_dist = np.maximum(proj_dist, 0.1)

        # Base image buffer: (H, W, 3) RGB
        img = np.empty((h, w, 3), dtype=np.uint8)
        # Ceiling: dark slate
        img[:h // 2, :, :] = [45, 55, 72]
        # Floor: light surface
        img[h // 2:, :, :] = [180, 185, 195]

        # Calculate projected wall height per column
        wall_h = np.clip((h * 1.2 / proj_dist).astype(int), 0, h)
        y_top = np.clip((h - wall_h) // 2, 0, h)
        y_bot = np.clip(y_top + wall_h, 0, h)

        # Distance-based lighting intensity
        intensity = np.clip(240 - proj_dist * 10, 50, 235).astype(np.uint8)

        for col in range(w):
            yt = y_top[col]
            yb = y_bot[col]
            if yb > yt:
                inten = intensity[col]
                col_mod = 0.9 if (col % 20 == 0) else 1.0
                r = int(inten * 0.75 * col_mod)
                g = int(inten * 0.85 * col_mod)
                b = int(inten * 0.95 * col_mod)
                img[yt:yb, col] = [r, g, b]

        return img.tobytes()

    def publish_camera(self):
        img_bytes = self._render_camera_image()
        msg = Image()
        msg.header.stamp = self.stamp
        msg.header.frame_id = 'camera_link'
        msg.height = self._camera_height
        msg.width = self._camera_width
        msg.encoding = 'rgb8'
        msg.is_bigendian = 0
        msg.step = self._camera_width * 3
        msg.data = img_bytes
        self.camera_pub.publish(msg)

    def publish_odom(self):
        odom = Odometry()
        odom.header.stamp = self.stamp
        odom.header.frame_id = 'odom'
        odom.child_frame_id = 'base_link'
        
        p = self.odom_pose
        odom.pose.pose.position.x = p['x']
        odom.pose.pose.position.y = p['y']
        odom.pose.pose.position.z = 0.0
        odom.pose.pose.orientation.z = math.sin(p['theta'] / 2.0)
        odom.pose.pose.orientation.w = math.cos(p['theta'] / 2.0)
        
        # 1. Pose Covariance (Global 'odom' frame)
        # ความคลาดเคลื่อนตำแหน่งโลก (Global) ต้องสะสมและเพิ่มขึ้นทั้งแกน X และ Y
        pose_cov = [0.0] * 36
        pose_cov[0]  = 0.01  # Global X
        pose_cov[7]  = 0.01  # Global Y (แก้ตรงนี้: ห้ามเป็น 1e-5 เด็ดขาด)
        pose_cov[14] = 1e-5  # Global Z
        pose_cov[21] = 1e-5  # Roll
        pose_cov[28] = 1e-5  # Pitch
        pose_cov[35] = 0.01  # Yaw
        odom.pose.covariance = pose_cov
        
        # Report what the robot actually did this tick, not the raw /cmd_vel
        # command -- the ackermann branch above clamps steering angle (and can
        # override vx via creep/pre-steer), so self.cmd_vel can disagree with
        # the pose that was actually integrated. See F-02 in the DOE audit.
        # With an odometry/slip knob on, this is what wheel odometry measured
        # (odom_vx/vy/w); otherwise it is the achieved twist itself.
        odom.twist.twist.linear.x = self.odom_vx
        odom.twist.twist.linear.y = 0.0 if self.kinematic_model == 'diff_drive' else self.odom_vy
        odom.twist.twist.angular.z = self.odom_w
        
        # 2. Twist Covariance (Local 'base_link' frame)
        # ความเร็วในมุมมองหุ่น (Local) แบบ Diff-Drive ไม่ไถลข้าง แกน Y จึงเป็น 1e-5 ได้
        twist_cov = [0.0] * 36
        twist_cov[0]  = 0.01 if self.kinematic_model == 'diff_drive' else 0.001  # Local X (Forward)
        twist_cov[7]  = 1e-5 if self.kinematic_model == 'diff_drive' else 0.001  # Local Y (Lateral/Slip)
        twist_cov[14] = 1e-5 # Local Z
        twist_cov[21] = 1e-5 # Roll
        twist_cov[28] = 1e-5 # Pitch
        twist_cov[35] = 0.01 # Yaw
        odom.twist.covariance = twist_cov
        
        self.odom_pub.publish(odom)

    def publish_ground_truth(self):
        """/ground_truth/odom: the true pose (world = map frame) and the achieved twist."""
        gt = Odometry()
        gt.header.stamp = self.stamp
        gt.header.frame_id = 'map'
        gt.child_frame_id = 'base_link'
        gt.pose.pose.position.x = self.pose['x']
        gt.pose.pose.position.y = self.pose['y']
        gt.pose.pose.orientation.z = math.sin(self.pose['theta'] / 2.0)
        gt.pose.pose.orientation.w = math.cos(self.pose['theta'] / 2.0)
        gt.twist.twist.linear.x = float(self.achieved_vx)
        gt.twist.twist.linear.y = float(self.achieved_vy)
        gt.twist.twist.angular.z = float(self.achieved_w)
        self.ground_truth_pub.publish(gt)

    def check_collision(self, new_x, new_y):
        # Vectorized point-to-segment distance for all walls at once
        px = new_x - self.wall_x3  # (N,)
        py = new_y - self.wall_y3  # (N,)
        t = np.clip((px * self._wall_dx + py * self._wall_dy) / self._wall_len_sq, 0.0, 1.0)
        dist_sq = (new_x - self.wall_x3 - t * self._wall_dx) ** 2 + \
                  (new_y - self.wall_y3 - t * self._wall_dy) ** 2
        return bool(np.any(dist_sq < self._robot_radius_sq))

    def _is_collision(self, x, y, theta):
        """Dispatch to the footprint check matching geometry_type."""
        if self.geometry_type == 'rectangle':
            return self.check_collision_rect(x, y, theta)
        return self.check_collision(x, y)

    def check_collision_rect(self, x, y, theta):
        """Oriented rectangular footprint vs. wall segments.

        Transforms every wall segment into the robot's local frame (rotate
        by -theta, translate by -x,-y) and runs a vectorized slab
        (Liang-Barsky) segment-vs-AABB test against
        [ox - half_length, ox + half_length] x [oy - half_width, oy + half_width],
        where (ox, oy) is the footprint box's centre in the base_link frame.
        The offset is applied by shifting the local wall coordinates, which
        keeps the box axis-aligned and the slab test untouched. Returns True
        if any wall segment intersects the box.
        """
        c = math.cos(-theta)
        s = math.sin(-theta)
        x3 = self.wall_x3 - x
        y3 = self.wall_y3 - y
        x4 = self.wall_x4 - x
        y4 = self.wall_y4 - y
        lx3 = x3 * c - y3 * s - self._foot_ox
        ly3 = x3 * s + y3 * c - self._foot_oy
        lx4 = x4 * c - y4 * s - self._foot_ox
        ly4 = x4 * s + y4 * c - self._foot_oy

        dx = lx4 - lx3
        dy = ly4 - ly3

        hl, hw = self._half_length, self._half_width

        # Liang-Barsky clip params for the 4 box boundaries: left, right,
        # bottom, top (in the box's own axis-aligned local frame).
        p = np.stack([-dx, dx, -dy, dy])                        # (4, N)
        q = np.stack([lx3 + hl, hl - lx3, ly3 + hw, hw - ly3])  # (4, N)

        t0 = np.zeros_like(dx)
        t1 = np.ones_like(dx)
        reject = np.zeros_like(dx, dtype=bool)

        for i in range(4):
            pi, qi = p[i], q[i]
            parallel = np.abs(pi) < 1e-12
            reject |= parallel & (qi < 0.0)
            r = np.where(parallel, 0.0, qi / np.where(parallel, 1.0, pi))
            t0 = np.where((~parallel) & (pi < 0.0), np.maximum(t0, r), t0)
            t1 = np.where((~parallel) & (pi > 0.0), np.minimum(t1, r), t1)

        hit = (~reject) & (t0 <= t1)
        return bool(np.any(hit))

def main(args=None):
    rclpy.init(args=args)
    node = AmrSimulator()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        # Ctrl-C, or the SIGINT the dashboard's map-server sends on stop.
        # Without this the exception escaped main(), the process died from the
        # signal instead of returning, and ros2 launch logged every single
        # stop as "process has died [exit code -2]" -- noise that would hide a
        # real crash. destroy_node()/shutdown() never ran either.
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

if __name__ == '__main__':
    main()