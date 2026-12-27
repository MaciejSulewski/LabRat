# The result of one run.
string maze
string robot
string algorithm
# A name of micromouse_core.mission.Phase, or LOST.
string outcome
# Seconds; -1 = not done.
float64 search_time
float64 speed_run_time
uint32 cells_visited
# Moves from cell to cell; 0 if the outcome is not FINISHED.
uint32 path_length
