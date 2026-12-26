---
status: accepted
date: 2026-12-26
---
# ADR-002 Distance sensor on the CPU lidar

**Decision [call]:** The robot's distance sensor uses Gazebo 10's CPU lidar (sensor type `lidar`, system plugin `gz-sim-cpu-lidar-system`) instead of `gpu_lidar`. It casts rays through the physics engine, so the server needs no graphics at all. It requires the DART engine with the `bullet` collision detector. This stays inside approach B of [[2026-12-26-labrat-design]] (motion and sensors in Gazebo, noise built in).

**Consequences**

- The launch option `sensor_rendering` from the design is dropped: there is nothing to choose.
- The end-to-end test needs no software rendering in CI.
- The sensor sees collision shapes, not visuals, so every wall needs a collision shape.
- The world generator puts all walls in one link; one link per wall was slower.
- RViz needs `QT_QPA_PLATFORM=xcb` under Wayland (it aborts without it).

**Measured on this machine** (prototype: robot with diff drive, IMU at 100 Hz, 5 noisy beams at 50 Hz, no crash in any run; one run per row, so read the speeds as rough):

| Setup | Simulated / real time |
|---|---|
| 274 walls, one link per wall, 2 ms step, no window | about 1.2 |
| 274 walls in one link, 2 ms step, no window | about 1.8 |
| same at half scale, 1 ms step, no window | about 0.8 |
| 81 walls, Gazebo window and RViz on the AMD driver | 0.6; 0.8 without the pace limit |

- The half-size robot also drove at a 2 ms step.
- With both windows the simulation is slower than real time, and the number of walls hardly matters. The cause is not known; the server was not using a full core. Per the design this does not trigger approach A: `gui:=false` is the way out, and T-008 looks at it once more.

**The `gpu_lidar` crash is not constant.** The design records a crash in 5 of 5 sequential runs on the AMD driver. Later on 2026-12-26 Gazebo's example world ran 3 times in a row on the same driver (`D3D12 (AMD Radeon(TM) Graphics)` in the OGRE log) without a crash and with full readings: headless, about 10 s each. What differed is not known, so the problem is not considered solved. The decision does not depend on it: the CPU lidar behaves the same in CI, in WSL2 and on machines without a graphics card.

`MESA_LOADER_DRIVER_OVERRIDE=radeonsi`, often advised for AMD, does not help in WSL2: the card is reached through `d3d12`, and the override fell back to software rendering (`llvmpipe`).

**Alternatives:** `gpu_lidar` with software rendering (works, but needs environment workarounds and an unproven CI setup); an own sensor node (approach A, more code).
