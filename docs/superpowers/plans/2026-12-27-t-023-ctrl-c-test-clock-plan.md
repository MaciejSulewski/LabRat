# T-023 The Ctrl+C test of the navigator does not fail by load

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development.

**Goal:** `test_ctrl_c_ends_without_a_traceback` in `test_navigator.py` gets its first goal
however late the node discovers the action server.

**Cause (reproduced):** the node runs on simulated time and the test never publishes `/clock`,
so the node's timer never fires. Only the arrival of `/walls` calls `_advance`. If the action
server of `/move` is not discovered at that moment, no goal is ever sent and the 10 s wait
fails. With the server made 4 s late: no goal in 12 s without a clock, a goal at once after the
server appears with a running clock.

**Call [call]:** the fix is in the test. In a simulation `/clock` runs and the timer retries, so
the node does not change. `test_launch.py` and `test_motion.py` do not share the pattern.

**Tech Stack:** pytest, rclpy.

## Global Constraints

- Change only `micromouse_control/test/test_navigator.py`. Smallest change.
- Lint is `ament_flake8` (single quotes, 99 columns).
- Own `ROS_DOMAIN_ID` (the file's `DOMAIN = 103`); stop only processes you started.

### Task 1: A running clock while the test waits for the goal

**Files:**
- Modify: `micromouse_control/test/test_navigator.py` (`test_ctrl_c_ends_without_a_traceback`)

- [ ] **Step 1: Make the test fail for the cause.** Temporarily, in this test only: call
  `fake.server.destroy()` after `FakeMotion(CORRIDOR)` is made, and inside the wait loop create
  the `ActionServer` again (same arguments as in `FakeMotion.__init__`, assigned to
  `fake.server`) once 4 s have passed. Run it:

  `source /opt/ros/lyrical/setup.bash && source ~/ros2_ws/install/setup.bash && python3 -m pytest -q -p no:cacheprovider micromouse_control/test/test_navigator.py -k ctrl_c`

  Expected: FAIL on `assert time.monotonic() < end and process.poll() is None`.

- [ ] **Step 2: Publish the clock in the wait loop.** Each pass publishes
  `Clock(clock=Time(seconds=time.monotonic()).to_msg())` on `fake.clock_sender`, with a
  one-line comment: the node's timer runs on this clock and retries while the action server is
  not yet known. Run Step 1's command with the late server still in place. Expected: PASS.

- [ ] **Step 3: Remove the temporary late server** and run the test 40 times
  (`for i in $(seq 40)`), counting failures. Expected: 0 of 40. `git diff` shows only the
  clock lines.

- [ ] **Step 4: Commit** `fix: give the navigator's Ctrl+C test a running clock`.
