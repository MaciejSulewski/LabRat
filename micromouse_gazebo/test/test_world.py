from pathlib import Path
import xml.etree.ElementTree as ElementTree

from ament_index_python.packages import get_package_share_directory
from micromouse_core.maze import Heading, load_maze, Maze
from micromouse_gazebo.world import build_world
import pytest
import xacro
import yaml

DESCRIPTION = Path(get_package_share_directory('micromouse_description'))
ROBOT = yaml.safe_load((DESCRIPTION / 'config' / 'classic.yaml').read_text())['robot']


def world(maze, cell_size):
    return ElementTree.fromstring(build_world(maze, ROBOT | {'cell_size': cell_size}))


def maze_links(root):
    return root.findall(".//model[@name='maze']/link")


def numbers(element, path):
    return [float(word) for word in element.findtext(path).split()]


@pytest.mark.parametrize('cell_size', [0.18, 0.09])
def test_one_collision_for_every_wall_and_all_in_one_link(cell_size):
    maze = load_maze('tiny')
    [link] = maze_links(world(maze, cell_size))
    assert len(link.findall('collision')) == len(maze.walls())
    assert len(link.findall('visual')) == len(maze.walls())


@pytest.mark.parametrize('cell_size', [0.18, 0.09])
@pytest.mark.parametrize('heading, centre, along_x', [
    (Heading.N, (0.5, 1), True),
    (Heading.E, (1, 0.5), False),
    (Heading.S, (0.5, 0), True),
    (Heading.W, (0, 0.5), False),
])
def test_wall_position_and_size(cell_size, heading, centre, along_x):
    maze = Maze(1, 1, (0, 0), Heading.N, frozenset(), frozenset({((0, 0), heading)}))
    [wall] = maze_links(world(maze, cell_size))[0].findall('collision')
    height, thickness = ROBOT['wall_height'], ROBOT['wall_thickness']
    assert numbers(wall, 'pose') == pytest.approx(
        [centre[0] * cell_size, centre[1] * cell_size, height / 2, 0, 0, 0])
    # One thickness longer than the cell, so that two walls close their corner.
    length = cell_size + thickness
    sides = [length, thickness] if along_x else [thickness, length]
    assert numbers(wall, 'geometry/box/size') == pytest.approx([*sides, height])


def test_physics_is_dart_with_the_bullet_detector_and_a_2_ms_step():
    physics = world(load_maze('tiny'), 0.18).find('world/physics')
    assert physics.get('type') == 'dart'
    assert physics.findtext('dart/collision_detector') == 'bullet'
    assert float(physics.findtext('max_step_size')) == 0.002


def test_robot_description_carries_the_noise_and_the_wheel_error():
    robot_file = DESCRIPTION / 'config' / 'classic.yaml'
    urdf = ElementTree.fromstring(xacro.process_file(
        str(DESCRIPTION / 'urdf' / 'micromouse.urdf.xacro'),
        mappings={'robot_file': str(robot_file)}).toxml())
    assert ROBOT['lidar_noise'] > 0
    assert float(urdf.findtext(".//sensor[@type='lidar']//noise/stddev")) == ROBOT['lidar_noise']
    assert ROBOT['gyro_noise'] > 0
    gyro = urdf.findtext(".//sensor[@type='imu']/imu/angular_velocity/z/noise/stddev")
    assert float(gyro) == ROBOT['gyro_noise']
    assert urdf.findtext(".//sensor[@type='imu']/imu/enable_orientation") == 'false'
    assumed = float(urdf.findtext('.//plugin/wheel_radius'))
    assert assumed == pytest.approx(
        ROBOT['wheel_radius'] * (1 + ROBOT['wheel_radius_error']))
