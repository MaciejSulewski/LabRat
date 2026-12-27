"""The launch files: wrong names, windows, Ctrl+C, a dead process and no mouse."""
from contextlib import contextmanager
import importlib.util
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import time

from ament_index_python.packages import get_package_share_directory
from gazebo_processes import gazebo_environment, processes_in
from launch import LaunchContext
from launch.utilities import perform_substitutions
import pytest

LAUNCH = Path(get_package_share_directory('micromouse_bringup')) / 'launch'


@contextmanager
def ros2_launch(partition, temporary, *arguments):
    """Run ros2 launch in its own process group, the way a terminal does."""
    log = tempfile.TemporaryFile('w+')
    process = subprocess.Popen(
        ['ros2', 'launch', 'micromouse_bringup', *arguments],
        # The world is a temporary file, so this shows where it went.
        env=os.environ | gazebo_environment(partition) | {'TMPDIR': str(temporary)},
        stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        yield process, log
    finally:
        # Only what this launch started can carry its partition.
        for pid in processes_in(partition):
            os.kill(pid, signal.SIGKILL)
        process.wait(10)


def read(log):
    log.seek(0)
    return log.read()


def wait_for(text, log, seconds=60):
    end = time.monotonic() + seconds
    while text not in read(log):
        assert time.monotonic() < end, f'"{text}" not in:\n{read(log)}'
        time.sleep(0.1)


@pytest.mark.parametrize('option, known', [
    ('maze', 'island, simple, tiny'),
    ('robot', 'classic, half'),
    ('algorithm', 'flood_fill, wall_follower'),
])
def test_unknown_name_stops_the_launch_before_gazebo(option, known, tmp_path):
    partition = f'labrat-{os.getpid()}-{option}'
    with ros2_launch(partition, tmp_path, 'sim.launch.py', f'{option}:=nope',
                     'gui:=false', 'rviz:=false') as (process, log):
        assert process.wait(30) != 0
        output = read(log)
    assert f'known {option}s: {known}' in output
    assert 'process started' not in output


def test_ctrl_c_leaves_nothing_behind(tmp_path):
    partition = f'labrat-{os.getpid()}-ctrl-c'
    with ros2_launch(partition, tmp_path, 'gazebo.launch.py', 'maze:=tiny') as (process, log):
        # Printed by the node that puts the robot into the running server.
        wait_for('Entity creation successful', log)
        assert processes_in(partition)
        assert list(tmp_path.glob('*.sdf'))
        os.killpg(process.pid, signal.SIGINT)
        process.wait(30)
        assert processes_in(partition) == {}
    assert list(tmp_path.glob('*.sdf')) == []


def test_dead_server_ends_the_launch(tmp_path):
    partition = f'labrat-{os.getpid()}-dead-server'
    with ros2_launch(partition, tmp_path, 'gazebo.launch.py', 'maze:=tiny') as (process, log):
        wait_for('Entity creation successful', log)
        [server] = [pid for pid, command in processes_in(partition).items()
                    if 'gz-sim' in command]
        os.kill(server, signal.SIGKILL)
        process.wait(30)
        assert processes_in(partition) == {}


def test_failed_spawn_ends_the_launch(tmp_path):
    partition = f'labrat-{os.getpid()}-no-mouse'
    with ros2_launch(partition, tmp_path, 'gazebo.launch.py', 'maze:=tiny') as (process, log):
        wait_for('[create-4]: process started', log)
        # It waits for the server for a few seconds, so it is still there to be killed.
        [spawner] = [pid for pid, command in processes_in(partition).items()
                     if 'ros_gz_sim/create' in command]
        os.kill(spawner, signal.SIGKILL)
        process.wait(30)
        assert 'the mouse could not be put into the world' in read(log)
        assert processes_in(partition) == {}


def test_dead_navigator_ends_the_launch(tmp_path):
    partition = f'labrat-{os.getpid()}-dead-navigator'
    with ros2_launch(partition, tmp_path, 'sim.launch.py', 'maze:=tiny',
                     'gui:=false', 'rviz:=false') as (process, log):
        # Printed by the navigator once all the nodes work together.
        wait_for('phase SEARCH', log)
        [navigator] = [pid for pid, command in processes_in(partition).items()
                       if 'micromouse_control/navigator' in command]
        os.kill(navigator, signal.SIGKILL)
        process.wait(30)
        # The first such line is the cause; the others follow as the launch stops them.
        assert re.search(r'process\[(\w+)-\d+\] was required', read(log))[1] == 'navigator'
        assert processes_in(partition) == {}


def windows(monkeypatch, gui, rviz, wayland):
    """Return the commands of the windows sim.launch.py would open."""
    if wayland:
        monkeypatch.setenv('WAYLAND_DISPLAY', 'wayland-0')
    else:
        monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    spec = importlib.util.spec_from_file_location('sim', LAUNCH / 'sim.launch.py')
    sim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sim)
    context = LaunchContext()
    context.launch_configurations.update(gui=gui, rviz=rviz)
    result = {}
    for action in sim.generate_launch_description().entities:
        condition = getattr(action, 'condition', None)
        if condition is None or not condition.evaluate(context):
            continue
        command = [perform_substitutions(context, part) for part in action.cmd]
        env = {perform_substitutions(context, name): perform_substitutions(context, value)
               for name, value in action.additional_env or []}
        result[Path(command[0]).name] = (command, env)
    return result


def test_windows_follow_their_options(monkeypatch):
    assert windows(monkeypatch, 'false', 'false', True) == {}
    assert set(windows(monkeypatch, 'true', 'false', True)) == {'gz'}
    assert set(windows(monkeypatch, 'false', 'true', True)) == {'rviz2'}


def test_only_rviz_is_moved_to_x11_and_only_under_wayland(monkeypatch):
    under_wayland = windows(monkeypatch, 'true', 'true', True)
    assert under_wayland['rviz2'][1] == {'QT_QPA_PLATFORM': 'xcb'}
    assert under_wayland['gz'] == (['gz', 'sim', '-g'], {})
    assert windows(monkeypatch, 'true', 'true', False)['rviz2'][1] == {}


def test_rviz_shows_the_installed_view(monkeypatch):
    command = windows(monkeypatch, 'false', 'true', False)['rviz2'][0]
    view = Path(command[command.index('-d') + 1])
    assert view == LAUNCH.parent / 'config' / 'sim.rviz'
    assert view.is_file()
