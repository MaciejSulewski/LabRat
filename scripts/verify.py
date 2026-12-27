#!/usr/bin/env python3
"""Run every pre-PR gate and print one row per gate with its exit code."""
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ElementTree

ROOT = Path(__file__).resolve().parent.parent


def workspace(root):
    """Return where colcon builds: the workspace above src/, else the repository (CI)."""
    return root.parent.parent if root.parent.name == 'src' else root


def package_folders(root):
    # Packages sit directly in the repository; deeper down are only colcon's copies.
    return sorted(file.parent for file in root.glob('*/package.xml'))


def result_files(root, build):
    """Return the pytest.xml that each Python package with a test/ folder must write."""
    files = []
    for folder in package_folders(root):
        package = ElementTree.parse(folder / 'package.xml')
        if package.findtext('export/build_type') == 'ament_python' and (folder / 'test').is_dir():
            files.append(build / package.findtext('name') / 'pytest.xml')
    return files


def has_tests(file):
    try:
        return bool(ElementTree.parse(file).findall('.//testcase'))
    except (FileNotFoundError, ElementTree.ParseError):
        # ParseError: empty, or cut off when the test run was killed.
        return False


def without_tests(files):
    return [file for file in files if not has_tests(file)]


WORKSPACE = workspace(ROOT)
RESULTS = result_files(ROOT, WORKSPACE / 'build')
# --base-paths keeps other packages of the workspace out of these gates.
COLCON_BUILD = ['colcon', 'build', '--base-paths', str(ROOT)]
COLCON_TEST = ['colcon', 'test', '--base-paths', str(ROOT), '--return-code-on-test-failure',
               '--event-handlers', 'console_cohesion+']
# Each gate is a command and the folder it runs in. These are independent of each other,
# so they run at the same time, after the build.
GATES = {
    'test': ([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
              'scripts', '.claude/hooks'], ROOT),
    'lint': (['ament_flake8', 'scripts', '.claude/hooks',
              *(str(folder) for folder in package_folders(ROOT))], ROOT),
    'ledger': ([sys.executable, 'scripts/check_ledger.py'], ROOT),
}


def run_gates(gates, logs):
    """Run the gates side by side, print their rows and return True if all passed."""
    running = {}
    passed = True
    for name, (command, folder) in gates.items():
        with (logs / f'{name}.log').open('w') as out:
            try:
                running[name] = subprocess.Popen(
                    command, cwd=folder, stdout=out, stderr=subprocess.STDOUT)
            except FileNotFoundError:
                passed = False
                print(f'FAIL {name:11} {command[0]} not found; '
                      'source /opt/ros/lyrical/setup.bash')
    for name, process in running.items():
        code = process.wait()
        log = logs / f'{name}.log'
        # colcon succeeds when it silently runs no tests, so look for the results.
        if name == 'colcon-test':
            for file in without_tests(RESULTS):
                code = code or 1
                with log.open('a') as out:
                    out.write(f'verify: no tests in {file}\n')
        passed &= code == 0
        print(f'{"FAIL" if code else "ok  "} {name:11} exit={code}  {log}')
        if code:
            print(log.read_text())
    return passed


def main():
    logs = Path(tempfile.mkdtemp(prefix='verify-'))
    start = time.monotonic()
    built = run_gates({'build': (COLCON_BUILD, WORKSPACE)}, logs)
    gates = dict(GATES)
    if built:
        # Results of an earlier run must not count for this one.
        for file in RESULTS:
            file.unlink(missing_ok=True)
        gates['colcon-test'] = (COLCON_TEST, WORKSPACE)
    else:
        print('FAIL colcon-test skipped: build failed')
    passed = run_gates(gates, logs) and built
    print(f'verify: {"ok" if passed else "FAILED"} in {time.monotonic() - start:.0f}s')
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
