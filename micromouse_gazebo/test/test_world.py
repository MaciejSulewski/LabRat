from pathlib import Path
import subprocess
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
    # The white sides and the red top.
    assert len(link.findall('visual')) == 2 * len(maze.walls())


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


def test_the_floor_is_a_box_with_its_top_at_zero():
    # Not a plane: on one the wheels slip more in some simulations (T-020).
    collision = world(load_maze('tiny'), 0.18).find(".//model[@name='ground']/link/collision")
    size = numbers(collision, 'geometry/box/size')
    assert numbers(collision, 'pose')[2] + size[2] / 2 == pytest.approx(0)


def expand(robot_file):
    return ElementTree.fromstring(xacro.process_file(
        str(DESCRIPTION / 'urdf' / 'micromouse.urdf.xacro'),
        mappings={'robot_file': str(robot_file)}).toxml())


def numbers_of(element, attribute):
    assert element is not None
    return [float(word) for word in element.get(attribute).split()]


def collision_edges(urdf):
    """Return the y of both sides of every collision shape, seen from base_link."""
    joints = {joint.find('child').get('link'): origin_y(joint) for joint in urdf.findall('joint')}
    edges = []
    for link in urdf.findall('link'):
        for collision in link.findall('collision'):
            y = joints.get(link.get('name'), 0) + origin_y(collision)
            box, sphere = collision.find('geometry/box'), collision.find('geometry/sphere')
            half = (float(box.get('size').split()[1]) / 2 if box is not None
                    else float(sphere.get('radius')))
            edges += [y - half, y + half]
    return edges


def origin_y(element):
    """Return how far to the left the origin of a joint or a shape is; none means zero."""
    origin = element.find('origin')
    return 0 if origin is None else float(origin.get('xyz', '0 0 0').split()[1])


ROBOT_FILES = pytest.mark.parametrize(
    'robot_file', sorted(DESCRIPTION.glob('config/*.yaml')), ids=lambda path: path.stem)


WHITE = [0.9, 0.9, 0.9, 1]
BLUE = [0.1, 0.4, 0.9, 1]
ORANGE = [1, 0.5, 0, 1]
RED = [0.9, 0.1, 0.1, 1]


def test_every_wall_is_white_with_a_red_top():
    maze = load_maze('tiny')
    [link] = maze_links(world(maze, 0.18))
    height = ROBOT['wall_height']
    collisions, visuals = link.findall('collision'), link.findall('visual')
    assert len(visuals) == 2 * len(collisions) == 2 * len(maze.walls())
    for wall, sides, top in zip(collisions, visuals[::2], visuals[1::2]):
        # What the lidar sees stays one box of the whole height.
        x, y = numbers(wall, 'pose')[:2]
        size_x, size_y, size_z = numbers(wall, 'geometry/box/size')
        assert size_z == pytest.approx(height)
        # The two visuals share its footprint and lie one on the other, without overlap.
        for visual, colour, low, high in ((sides, WHITE, 0, 0.9), (top, RED, 0.9, 1)):
            assert numbers(visual, 'pose') == pytest.approx(
                [x, y, (low + high) / 2 * height, 0, 0, 0])
            assert numbers(visual, 'geometry/box/size') == pytest.approx(
                [size_x, size_y, (high - low) * height])
            for part in ('ambient', 'diffuse'):
                assert numbers(visual, f'material/{part}') == colour


@ROBOT_FILES
def test_the_mouse_has_its_colours_in_rviz_and_in_gazebo(robot_file, tmp_path):
    urdf = expand(robot_file)
    colours = {link.get('name'): [numbers_of(visual.find('material/color'), 'rgba')
                                  for visual in link.findall('visual')]
               for link in urdf.findall('link') if link.find('visual') is not None}
    assert colours == {'base_link': [BLUE], 'left_wheel': [ORANGE], 'right_wheel': [ORANGE]}
    file = tmp_path / 'mouse.urdf'
    file.write_text(ElementTree.tostring(urdf, encoding='unicode'))
    sdf = ElementTree.fromstring(subprocess.run(
        ['gz', 'sdf', '-p', str(file)], capture_output=True, text=True, check=True).stdout)
    for link, [colour] in colours.items():
        [visual] = sdf.findall(f".//link[@name='{link}']/visual")
        for part in ('ambient', 'diffuse'):
            assert numbers(visual, f'material/{part}') == pytest.approx(colour)


@ROBOT_FILES
def test_the_mouse_is_as_wide_as_body_width(robot_file):
    width = yaml.safe_load(robot_file.read_text())['robot']['body_width']
    edges = collision_edges(expand(robot_file))
    assert max(edges) - min(edges) == pytest.approx(width)


@ROBOT_FILES
def test_robot_description_carries_the_noise_and_the_wheel_error(robot_file):
    robot = yaml.safe_load(robot_file.read_text())['robot']
    urdf = expand(robot_file)
    assert robot['lidar_noise'] > 0
    assert float(urdf.findtext(".//sensor[@type='lidar']//noise/stddev")) == robot['lidar_noise']
    assert robot['gyro_noise'] > 0
    gyro = urdf.findtext(".//sensor[@type='imu']/imu/angular_velocity/z/noise/stddev")
    assert float(gyro) == robot['gyro_noise']
    assert urdf.findtext(".//sensor[@type='imu']/imu/enable_orientation") == 'false'
    assumed = float(urdf.findtext('.//plugin/wheel_radius'))
    assert assumed == pytest.approx(
        robot['wheel_radius'] * (1 + robot['wheel_radius_error']))
