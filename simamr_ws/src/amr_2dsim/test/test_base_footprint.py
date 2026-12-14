"""base_footprint: sent below base_link, unless the robot file has its own."""
import time

from amr_2dsim.simulator_node import AmrSimulator, urdf_has_link
import pytest
import rclpy
from rclpy.qos import DurabilityPolicy, QoSProfile
from tf2_msgs.msg import TFMessage

OWN = '<link name="base_footprint"/>'


@pytest.mark.parametrize('extra, expected', [('', [('base_link', 'base_footprint')]), (OWN, [])])
def test_static_transform(tmp_path, extra, expected):
    path = tmp_path / 'r.urdf'
    path.write_text(f'<robot name="r"><link name="base_link"/>{extra}</robot>')
    rclpy.init(args=['--ros-args', '-p', f'urdf_file:={path}'])
    node = AmrSimulator()
    listener = rclpy.create_node('listener')
    try:
        got = []
        listener.create_subscription(
            TFMessage, '/tf_static',
            lambda m: got.extend((t.header.frame_id, t.child_frame_id) for t in m.transforms),
            QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        end = time.time() + (5.0 if expected else 1.5)
        while time.time() < end and not got:
            rclpy.spin_once(listener, timeout_sec=0.1)
        assert got == expected
    finally:
        listener.destroy_node()
        node.destroy_node()
        rclpy.shutdown()


def test_unreadable_robot_file_has_no_links(tmp_path):
    assert not urdf_has_link('', 'base_footprint')
    broken = tmp_path / 'broken.urdf'
    broken.write_text('<robot><link name="base_footprint"')
    assert not urdf_has_link(str(broken), 'base_footprint')
