"""/wheel/encoder: one tick count per wheel, and the counts give the motion back."""
import math

from amr_2dsim.simulator_node import AmrSimulator, encoder_wheels
import numpy as np
import pytest
import rclpy
from std_srvs.srv import Trigger

URDF = """<robot name="r"><amr_sim_config><kinematic_model>{model}</kinematic_model>
<wheel_base>0.385</wheel_base><axle_track>0.345</axle_track><omni_wheel_count>{n}</omni_wheel_count>
<ticks_per_meter>100000</ticks_per_meter></amr_sim_config></robot>"""


@pytest.fixture
def make(tmp_path):
    nodes = []

    def _make(model, n=3):
        path = tmp_path / 'r.urdf'
        path.write_text(URDF.format(model=model, n=n))
        rclpy.init(args=['--ros-args', '-p', f'urdf_file:={path}'])
        nodes.append(AmrSimulator())
        return nodes[0]

    yield _make
    nodes[0].destroy_node()
    rclpy.shutdown()


def counts(node, vx, vy, w, ticks=20):
    """Drive for `ticks` steps of 50 ms and return what the last message says."""
    node.encoder_pub = type('P', (), {'publish': lambda self, m: setattr(self, 'msg', m.data)})()
    node.cmd_vel = {'vx': vx, 'vy': vy, 'w': w}
    for _ in range(ticks):
        node.last_time = math.inf  # the node then takes its nominal 50 ms step
        node.timer_callback()
    assert node.encoder_pub.msg.startswith('ENC:')
    return [int(v) for v in node.encoder_pub.msg[4:].split(',')]


@pytest.mark.parametrize('motion, signs', [
    ((0.2, 0.0, 0.0), [1, 1, 1, 1]),       # forward
    ((0.0, 0.2, 0.0), [-1, 1, 1, -1]),     # slide left
    ((0.0, 0.0, 0.4), [-1, 1, -1, 1]),     # turn left on the spot
])
def test_mecanum_has_four_counts_with_the_right_signs(make, motion, signs):
    got = counts(make('mecanum'), *motion)     # front-left, front-right, rear-left, rear-right
    assert [int(math.copysign(1, v)) for v in got] == signs
    assert max(map(abs, got)) - min(map(abs, got)) <= 1


@pytest.mark.parametrize('model, n, wheels', [
    ('diff_drive', 3, 2), ('ackermann', 3, 2), ('mecanum', 3, 4), ('omni', 3, 3), ('omni', 4, 4)])
def test_one_count_per_wheel(make, model, n, wheels):
    assert len(counts(make(model, n), 0.2, 0.0, 0.0, ticks=2)) == wheels


@pytest.mark.parametrize('model, n', [('mecanum', 3), ('omni', 3), ('omni', 4)])
def test_the_counts_give_the_motion_back(model, n):
    wheels = np.array(encoder_wheels(model, 0.385, 0.345, n))
    motion = np.array([0.3, -0.2, 0.5])
    assert np.linalg.lstsq(wheels, wheels @ motion, rcond=None)[0] == pytest.approx(motion)


def test_diff_drive_turns_about_the_axle_track():
    left, right = encoder_wheels('diff_drive', 0.2, 0.325, 3)       # tango
    assert right[2] - left[2] == pytest.approx(0.325)
    left, right = encoder_wheels('diff_drive', 0.5, None, 3)        # no <axle_track> in the file
    assert right[2] - left[2] == pytest.approx(0.5)


def test_axle_track_zero_means_not_given():
    assert encoder_wheels('diff_drive', 0.5, 0.0, 3) == encoder_wheels('diff_drive', 0.5, None, 3)


def test_effect_state_goes_out_every_tick(make):
    node = make('diff_drive')
    sent = []
    node.effect_pub = type('P', (), {'publish': lambda self, m: sent.append(m.data)})()
    node.timer_callback()
    node.actuate_callback(Trigger.Request(), Trigger.Response())
    node.timer_callback()
    node.effect_timer_callback()
    node.timer_callback()
    assert sent == [False, True, False]
