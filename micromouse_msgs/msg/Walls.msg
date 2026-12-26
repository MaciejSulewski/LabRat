# The walls of cell (x, y). The index of walls is a value of micromouse_core.maze.Heading,
# each entry is a value of micromouse_core.known_maze.Wall.
std_msgs/Header header
uint8 x
uint8 y
uint8[4] walls
