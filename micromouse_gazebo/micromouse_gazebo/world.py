"""The Gazebo world of a maze: ground, light and walls. The mouse is added at launch."""
from micromouse_core.maze import Heading, Maze

# Where the middle of each side of a cell is, in cells from its south-west corner.
SIDE_CENTRES = {Heading.N: (0.5, 1), Heading.E: (1, 0.5), Heading.S: (0.5, 0),
                Heading.W: (0, 0.5)}

# Plugins named in a world replace Gazebo's default set, so all that are needed are here.
# UserCommands serves the request that puts the mouse into the running world.
# The bullet detector is what lets the physics engine cast the lidar's rays.
# The floor is a box, not a plane: on a plane the bullet detector places the contacts of the
# wheels up to 0.06 mm wrong, and the wheels slipped up to 1.5 % in some simulations.
WORLD = """<?xml version="1.0"?>
<sdf version="1.9">
  <world name="maze">
    <physics name="physics" type="dart">
      <max_step_size>0.002</max_step_size>
      <real_time_factor>1.0</real_time_factor>
      <dart><collision_detector>bullet</collision_detector></dart>
    </physics>
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system"
            name="gz::sim::systems::SceneBroadcaster"/>
    <plugin filename="gz-sim-cpu-lidar-system" name="gz::sim::systems::CpuLidar"/>
    <plugin filename="gz-sim-imu-system" name="gz::sim::systems::Imu"/>
    <light type="directional" name="sun">
      <direction>-0.3 0.2 -0.9</direction>
    </light>
    <model name="ground">
      <static>true</static>
      <link name="ground">
        <collision name="ground">
          <pose>0 0 -0.05 0 0 0</pose>
          <geometry><box><size>10 10 0.1</size></box></geometry>
        </collision>
        <visual name="ground">
          <geometry><plane><normal>0 0 1</normal><size>10 10</size></plane></geometry>
          <material><ambient>0.1 0.1 0.1 1</ambient><diffuse>0.1 0.1 0.1 1</diffuse></material>
        </visual>
      </link>
    </model>
    <model name="maze">
      <static>true</static>
      <link name="maze">
{walls}
      </link>
    </model>
  </world>
</sdf>
"""


def _material(colour):
    return f'<material><ambient>{colour}</ambient><diffuse>{colour}</diffuse></material>'


# White sides and a red top, which the black floor makes easy to see.
WHITE = _material('0.9 0.9 0.9 1')
RED = _material('0.9 0.1 0.1 1')
# The part of a wall's height that is red.
TOP = 0.1


def _shape(x, y, size_x, size_y, low, high):
    """Return the pose and geometry of a box that stands from height low to high."""
    return (f'<pose>{x} {y} {(low + high) / 2} 0 0 0</pose>'
            f'<geometry><box><size>{size_x} {size_y} {high - low}</size></box></geometry>')


def _box(number, x, y, size_x, size_y, height):
    """Return the collision (what the lidar sees) and the two visuals of one wall."""
    footprint = (x, y, size_x, size_y)
    edge = height * (1 - TOP)
    return (f'<collision name="c{number}">{_shape(*footprint, 0, height)}</collision>'
            f'<visual name="v{number}">{_shape(*footprint, 0, edge)}{WHITE}</visual>'
            f'<visual name="t{number}">{_shape(*footprint, edge, height)}{RED}</visual>')


def build_world(maze: Maze, robot: dict) -> str:
    """Return the world as SDF; robot is the robot: part of the robot file."""
    cell, thickness = robot['cell_size'], robot['wall_thickness']
    # One thickness longer than the cell, so that two walls close their corner.
    length = cell + thickness
    boxes = []
    for number, ((x, y), heading) in enumerate(maze.walls()):
        offset_x, offset_y = SIDE_CENTRES[heading]
        sizes = (length, thickness) if heading in (Heading.N, Heading.S) else (thickness, length)
        boxes.append(_box(number, (x + offset_x) * cell, (y + offset_y) * cell, *sizes,
                          robot['wall_height']))
    return WORLD.format(walls='\n'.join(boxes))
