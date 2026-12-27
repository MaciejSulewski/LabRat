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

from ament_index_python import packages
from ament_index_python.packages import get_package_prefix, get_package_share_directory
from gazebo_processes import gazebo_environment, processes_in
from launch import LaunchContext
from launch.actions import ExecuteProcess, OpaqueFunction, RegisterEventHandler
from launch.events import Shutdown
from launch.utilities import perform_substitutions
from micromouse_bringup.options import gazebo_camera, rviz_view
import pytest
import yaml

LAUNCH = Path(get_package_share_directory('micromouse_bringup')) / 'launch'


@contextmanager
def ros2_launch(partition, temporary, *arguments, environment=None):
    """Run ros2 launch in its own process group, the way a terminal does."""
    log = tempfile.TemporaryFile('w+')
    process = subprocess.Popen(
        ['ros2', 'launch', 'micromouse_bringup', *arguments],
        # The world is a temporary file, so this shows where it went.
        env=(os.environ | gazebo_environment(partition) | {'TMPDIR': str(temporary)}
             | (environment or {})),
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


def wait_for_process(name, partition, seconds=60):
    end = time.monotonic() + seconds
    while not any(name in command for command in processes_in(partition).values()):
        assert time.monotonic() < end, f'no process of {name}'
        time.sleep(0.1)


def off_screen(home):
    """Return the environment in which the Gazebo window is drawn nowhere."""
    real = Path(get_package_prefix('gz_sim_vendor'))
    # The usual 3D view crashes off-screen. The launch takes the window's config from
    # gz_sim_vendor, so it finds a stand-in for that package, with one small panel.
    fake = home / 'prefix'
    marker = fake / 'share' / 'ament_index' / 'resource_index' / 'packages' / 'gz_sim_vendor'
    marker.parent.mkdir(parents=True)
    marker.touch()
    vendor = fake / 'opt' / 'gz_sim_vendor'
    (vendor / 'share' / 'gz' / 'gz-sim' / 'gui').mkdir(parents=True)
    (vendor / 'libexec').symlink_to(real / 'opt' / 'gz_sim_vendor' / 'libexec')
    (vendor / 'share' / 'gz' / 'gz-sim' / 'gui' / 'gui.config').write_text(
        '<?xml version="1.0"?><plugin filename="WorldStats" name="World stats"/>\n'
        '<camera_pose>0 0 0 0 0 0</camera_pose>\n')
    return {'QT_QPA_PLATFORM': 'offscreen', 'HOME': str(home),
            'AMENT_PREFIX_PATH': f'{fake}{os.pathsep}{os.environ["AMENT_PREFIX_PATH"]}'}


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
                     'gui:=true', 'rviz:=false',
                     environment=off_screen(tmp_path)) as (process, log):
        # Printed by the navigator once all the nodes work together.
        wait_for('phase SEARCH', log)
        # The Gazebo window has to be there, or nothing is shown about its end.
        wait_for_process('gz-sim-gui-client', partition)
        [navigator] = [pid for pid, command in processes_in(partition).items()
                       if 'micromouse_control/navigator' in command]
        # A window that had already ended by itself would show nothing about its end.
        assert not re.search(r'\[gz-sim-gui-client-\d+\]: process has (died|finished)', read(log))
        os.kill(navigator, signal.SIGKILL)
        process.wait(30)
        # A window that crashed while the run was ending would show nothing about it either.
        assert 'Segmentation fault' not in read(log)
        # The first such line is the cause; the others follow as the launch stops them.
        assert re.search(r'process\[(\w+)-\d+\] was required', read(log))[1] == 'navigator'
        assert processes_in(partition) == {}


def windows(monkeypatch, tmp_path, gui, rviz, wayland, maze='simple', robot='classic'):
    """Return the windows sim.launch.py would open, and what it would do on shutdown."""
    if wayland:
        monkeypatch.setenv('WAYLAND_DISPLAY', 'wayland-0')
    else:
        monkeypatch.delenv('WAYLAND_DISPLAY', raising=False)
    # Both windows get a temporary file.
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path))
    spec = importlib.util.spec_from_file_location('sim', LAUNCH / 'sim.launch.py')
    sim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sim)
    context = LaunchContext()
    context.launch_configurations.update(gui=gui, rviz=rviz, maze=maze, robot=robot)
    result, on_shutdown = {}, []
    actions = list(sim.generate_launch_description().entities)
    for action in actions:
        condition = getattr(action, 'condition', None)
        if condition is None or not condition.evaluate(context):
            continue
        if isinstance(action, OpaqueFunction):
            # The functions that start the windows; what they return is looked at after them.
            actions.extend(action.execute(context))
    for action in actions:
        if isinstance(action, RegisterEventHandler):
            on_shutdown.append(action.event_handler)
        if not isinstance(action, ExecuteProcess):
            continue
        if action.condition is not None and not action.condition.evaluate(context):
            continue
        command = [perform_substitutions(context, part) for part in action.cmd]
        env = {perform_substitutions(context, name): perform_substitutions(context, value)
               for name, value in action.additional_env or []}
        result[Path(command[0]).name] = (command, env)

    def shut_down():
        for handler in on_shutdown:
            handler.handle(Shutdown(), context)

    return result, shut_down


def test_windows_follow_their_options(monkeypatch, tmp_path):
    def opened(gui, rviz):
        return set(windows(monkeypatch, tmp_path, gui, rviz, True)[0])

    assert opened('false', 'false') == set()
    assert list(tmp_path.iterdir()) == []
    # Without a window no file is written for it.
    assert opened('true', 'false') == {'gz-sim-gui-client'}
    assert [path.suffix for path in tmp_path.iterdir()] == ['.config']
    for path in tmp_path.iterdir():
        path.unlink()
    assert opened('false', 'true') == {'rviz2'}
    assert [path.suffix for path in tmp_path.iterdir()] == ['.rviz']


def test_only_rviz_is_moved_to_x11_and_only_under_wayland(monkeypatch, tmp_path):
    under_wayland = windows(monkeypatch, tmp_path, 'true', 'true', True)[0]
    assert under_wayland['rviz2'][1] == {'QT_QPA_PLATFORM': 'xcb'}
    [program, *_], environment = under_wayland['gz-sim-gui-client']
    assert Path(program).is_file() and environment == {}
    assert windows(monkeypatch, tmp_path, 'true', 'true', False)[0]['rviz2'][1] == {}


def test_missing_window_program_is_named_only_when_the_window_is_wanted(monkeypatch, tmp_path):
    real = packages.get_package_prefix
    # An installation without the program.
    monkeypatch.setattr(packages, 'get_package_prefix',
                        lambda name: str(tmp_path) if name == 'gz_sim_vendor' else real(name))
    assert windows(monkeypatch, tmp_path, 'false', 'false', False)[0] == {}
    with pytest.raises(RuntimeError, match=r'libexec/gz/sim\*/gz-sim-gui-client, found 0'):
        windows(monkeypatch, tmp_path, 'true', 'false', False)


def test_rviz_gets_the_installed_view_framed_for_the_maze(monkeypatch, tmp_path):
    opened, shut_down = windows(monkeypatch, tmp_path, 'false', 'true', False, 'tiny', 'half')
    command = opened['rviz2'][0]
    file = Path(command[command.index('-d') + 1])
    assert file.parent == tmp_path and file.suffix == '.rviz'
    given = yaml.safe_load(file.read_text())
    installed = yaml.safe_load((LAUNCH.parent / 'config' / 'sim.rviz').read_text())
    installed['Visualization Manager']['Views']['Current'].update(rviz_view('tiny', 'half'))
    assert given == installed
    shut_down()
    assert not file.exists()


def installed_gui_config():
    prefix = Path(get_package_prefix('gz_sim_vendor'))
    return (prefix / 'opt/gz_sim_vendor/share/gz/gz-sim/gui/gui.config').read_text()


def test_the_window_gets_the_installed_config_with_the_camera(monkeypatch, tmp_path):
    opened, shut_down = windows(monkeypatch, tmp_path, 'true', 'false', False, 'tiny', 'half')
    command = opened['gz-sim-gui-client'][0]
    file = Path(command[command.index('--gui-config') + 1])
    assert file.parent == tmp_path
    pose = f'<camera_pose>{gazebo_camera("tiny", "half")}</camera_pose>'
    expected, found = re.subn('<camera_pose>.*?</camera_pose>', pose, installed_gui_config())
    assert found == 1 and file.read_text() == expected
    shut_down()
    assert not file.exists()


@pytest.mark.parametrize('poses', [0, 2])
def test_a_changed_gazebo_config_is_an_error(monkeypatch, tmp_path, poses):
    prefix = tmp_path / 'prefix'
    vendor = prefix / 'opt' / 'gz_sim_vendor'
    (vendor / 'libexec' / 'gz' / 'sim0').mkdir(parents=True)
    (vendor / 'libexec' / 'gz' / 'sim0' / 'gz-sim-gui-client').touch()
    (vendor / 'share' / 'gz' / 'gz-sim' / 'gui').mkdir(parents=True)
    (vendor / 'share' / 'gz' / 'gz-sim' / 'gui' / 'gui.config').write_text(
        '<camera_pose>0 0 0 0 0 0</camera_pose>\n' * poses)
    real = packages.get_package_prefix
    monkeypatch.setattr(packages, 'get_package_prefix',
                        lambda name: str(prefix) if name == 'gz_sim_vendor' else real(name))
    with pytest.raises(RuntimeError, match=f'camera_pose.*found {poses}'):
        windows(monkeypatch, tmp_path, 'true', 'false', False)


def test_rviz_shows_what_the_lidar_sees():
    config = yaml.safe_load((LAUNCH.parent / 'config' / 'sim.rviz').read_text())
    [scan] = [display for display in config['Visualization Manager']['Displays']
              if display['Class'] == 'rviz_default_plugins/LaserScan']
    assert scan['Enabled'] and scan['Topic']['Value'] == '/scan'
    assert scan['Style'] == 'Flat Squares' and scan['Size (m)'] == 0.015
    assert scan['Color Transformer'] == 'FlatColor' and scan['Color'] == '255; 255; 0'
