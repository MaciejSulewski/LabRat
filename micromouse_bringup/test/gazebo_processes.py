"""What the tests that start Gazebo share: an own network name and a look for leftovers."""
import os
from pathlib import Path


def gazebo_environment(partition):
    # A partition and domain of their own keep the test away from a simulation the user runs.
    return {'GZ_PARTITION': partition, 'ROS_DOMAIN_ID': str(os.getpid() % 100 + 1)}


def processes_in(partition):
    """Return pid and command line of all other processes with this GZ_PARTITION."""
    wanted = f'GZ_PARTITION={partition}'.encode()
    found = {}
    for folder in Path('/proc').glob('[0-9]*'):
        try:
            if int(folder.name) != os.getpid() and wanted in (folder / 'environ').read_bytes(
            ).split(b'\0'):
                command = (folder / 'cmdline').read_bytes().replace(b'\0', b' ').decode()
                found[int(folder.name)] = command
        except OSError:
            pass
    return found
