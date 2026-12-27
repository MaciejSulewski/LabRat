import sys

import pytest
import verify


def package(root, name, build_type='ament_python', tests=True):
    folder = root / name
    folder.mkdir()
    (folder / 'package.xml').write_text(
        f'<package><name>{name}</name>'
        f'<export><build_type>{build_type}</build_type></export></package>')
    if tests:
        (folder / 'test').mkdir()


def result(build, name, cases):
    (build / name).mkdir(parents=True)
    (build / name / 'pytest.xml').write_text(
        f'<testsuites><testsuite>{"<testcase/>" * cases}</testsuite></testsuites>')


def test_workspace_is_above_src_or_else_the_repository(tmp_path):
    assert verify.workspace(tmp_path / 'ws/src/repo') == tmp_path / 'ws'
    assert verify.workspace(tmp_path / 'work/repo') == tmp_path / 'work/repo'


def test_only_python_packages_with_tests_need_results(tmp_path):
    package(tmp_path, 'tested')
    package(tmp_path, 'untested', tests=False)
    package(tmp_path, 'messages', build_type='ament_cmake')
    assert verify.result_files(tmp_path, tmp_path / 'build') == [
        tmp_path / 'build/tested/pytest.xml']


@pytest.mark.parametrize('cases, missing', [(None, True), (0, True), (1, False)])
def test_a_result_file_needs_at_least_one_test(tmp_path, cases, missing):
    if cases is not None:
        result(tmp_path, 'pkg', cases)
    file = tmp_path / 'pkg/pytest.xml'
    assert verify.without_tests([file]) == ([file] if missing else [])


@pytest.mark.parametrize('text', ['', '<testsuites><testsuite><testcase/>'])
def test_an_empty_or_cut_off_result_is_no_tests(monkeypatch, capsys, tmp_path, text):
    file = tmp_path / 'pytest.xml'
    file.write_text(text)
    monkeypatch.setattr(verify, 'RESULTS', [file])
    gate = ([sys.executable, '-c', ''], tmp_path)
    assert not verify.run_gates({'colcon-test': gate}, tmp_path)
    assert 'FAIL colcon-test' in capsys.readouterr().out


def test_a_colcon_test_that_leaves_no_result_fails(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(verify, 'RESULTS', [tmp_path / 'pytest.xml'])
    gate = ([sys.executable, '-c', ''], tmp_path)
    assert not verify.run_gates({'colcon-test': gate}, tmp_path)
    assert 'no tests in' in capsys.readouterr().out


def test_results_of_an_earlier_run_are_deleted_before_colcon_test(monkeypatch, tmp_path):
    file = tmp_path / 'pytest.xml'
    file.write_text('<testsuites/>')
    left = []

    def run_gates(gates, logs):
        if 'colcon-test' in gates:
            left.append(file.exists())
        return True

    monkeypatch.setattr(verify, 'RESULTS', [file])
    monkeypatch.setattr(verify, 'run_gates', run_gates)
    assert verify.main() == 0
    assert left == [False]


def test_lint_covers_every_package(tmp_path):
    package(tmp_path, 'one')
    assert verify.package_folders(tmp_path) == [tmp_path / 'one']


def test_a_failed_build_skips_colcon_test_and_fails(monkeypatch, capsys):
    ran = []

    def run_gates(gates, logs):
        ran.extend(gates)
        return 'build' not in gates

    monkeypatch.setattr(verify, 'run_gates', run_gates)
    assert verify.main() == 1
    assert 'colcon-test' not in ran and 'ledger' in ran
    assert 'FAIL colcon-test skipped' in capsys.readouterr().out
