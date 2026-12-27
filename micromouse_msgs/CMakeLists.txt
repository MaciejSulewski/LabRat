cmake_minimum_required(VERSION 3.20)
project(micromouse_msgs)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "action/Move.action"
  "msg/KnownMaze.msg"
  "msg/RunResult.msg"
  "msg/Walls.msg"
  DEPENDENCIES std_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
