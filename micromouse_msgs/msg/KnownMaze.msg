# What the mouse knows about the maze and how far the run is.
# Cells are listed row by row from (0, 0): (0, 0), (1, 0), ...
std_msgs/Header header
uint8 width
uint8 height
# 4 per cell, in the order of micromouse_core.maze.Heading; values of known_maze.Wall.
uint8[] walls
# One per cell, in the order of the cells; -1 = none.
int32[] values
# The cells of the path, one entry of each per cell.
uint8[] path_x
uint8[] path_y
# A name of micromouse_core.mission.Phase.
string phase
