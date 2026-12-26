#!/usr/bin/env python3
"""Run every pre-PR gate and print one row per gate with its exit code."""
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
# Gates are independent of each other, so they run at the same time.
GATES = {
    'test': [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
             'scripts', '.claude/hooks'],
    'lint': ['ament_flake8', 'scripts', '.claude/hooks'],
    'ledger': [sys.executable, 'scripts/check_ledger.py'],
}


def main():
    logs = Path(tempfile.mkdtemp(prefix='verify-'))
    start = time.monotonic()
    running = {}
    failed = False
    for name, command in GATES.items():
        log = logs / f'{name}.log'
        with log.open('w') as out:
            try:
                running[name] = subprocess.Popen(
                    command, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT)
            except FileNotFoundError:
                failed = True
                print(f'FAIL {name:8} {command[0]} not found; '
                      'source /opt/ros/lyrical/setup.bash')
    for name, process in running.items():
        code = process.wait()
        failed |= code != 0
        log = logs / f'{name}.log'
        print(f'{"FAIL" if code else "ok  "} {name:8} exit={code}  {log}')
        if code:
            print(log.read_text())
    print(f'verify: {"FAILED" if failed else "ok"} '
          f'in {time.monotonic() - start:.0f}s')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
