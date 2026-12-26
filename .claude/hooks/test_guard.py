import json
from pathlib import Path
import subprocess
import sys

from guard import check, segments
import pytest

BLOCKED = [
    'git push origin main',
    'git push origin HEAD:main',
    "git push origin 'main'",
    'cd x && git push origin HEAD:main',
    'git -C /c/x push origin main',
    'git -c core.x=y push origin main',
    'git push --all',
    'git push --mirror origin',
    'git push -f',
    'git push --force',
    'git push -fu origin feat/x',
    'git -C /c/x push --force origin feat/x',
    'git push --force-with-lease origin feat/x',
    'git push origin +feat/x',
    'git push origin --delete feat/x',
    'git push origin :feat/x',
    'git branch -D feat/x',
    'git branch -d feat/x',
    'git branch --delete feat/x',
    'git checkout -- docs/plan/Ledger.md',
    'git checkout HEAD -- src/x.py',
    'git checkout .',
    'git checkout -f main',
    'git restore docs/x.md',
    'git restore --staged --worktree x',
    'git reset --hard origin/main',
    'git clean -fd',
    'git clean --force',
    'git stash drop',
    'git stash clear',
    'gh pr merge 60 --merge --admin',
    'gh pr merge 60 --merge --delete-branch',
    'gh pr merge 60 -m -d',
    'gh pr close 60 --delete-branch',
    'gh repo edit --visibility private',
    'gh repo delete o/r',
    'gh repo rename x',
    'gh repo archive',
    'gh api -X DELETE repos/o/r/git/refs/heads/x',
    'gh api -XDELETE repos/o/r',
    'gh api --method=DELETE repos/o/r',
    'gh api -X PATCH repos/o/r -f visibility=private',
    'sleep 540; echo waited',
    'sleep 1m',
    'git push \\\n  --force origin feat/x',
    'gh pr merge 5 --merge \\\n  --delete-branch',
    "git add a.py  # don't add b\ngit push origin main",
    'echo hi & git push origin main',
]
ALLOWED = [
    'git push -u origin feat/t-107-verify-ledger-check',
    'git push origin feat/main-menu',
    'git push',
    'git push -u origin HEAD',
    'git -C /c/x push -u origin feat/x',
    'git checkout -q -b feat/x',
    'git switch main && git pull --ff-only',
    'git restore --staged docs/x.md',
    'git restore -S docs/x.md',
    'git branch -a',
    'git -C',
    'gh',
    'gh pr merge 60 --merge',
    'gh pr create --body-file body.md',
    'python3 scripts/verify.py 2>&1 | tail -3',
    'sleep 5',
    'gh pr checks 60 --watch --interval 30',
    'gh api repos/o/r/pulls/60',
    'pytest &> out.log',
    'gh api repos/o/r/issues/1/comments -f body="never use -X DELETE here"',
    # Mentions in messages and bodies are not commands.
    'git commit -m "docs: never git push origin main by hand"',
    'git log -S "git reset --hard"',
    'gh pr comment 64 --body "git checkout HEAD -- x; git restore x passes"',
    "git commit -F - <<'EOF'\nfix: plus gh pr merge --admin and sleep.\nEOF",
]


@pytest.mark.parametrize('command', BLOCKED)
def test_forbidden_commands_are_blocked(command):
    assert check(command, lambda d=None: 'feat/x')


@pytest.mark.parametrize('command', ALLOWED)
def test_everyday_commands_and_mentions_pass(command):
    assert check(command, lambda d=None: 'feat/x') is None


@pytest.mark.parametrize('command', [
    'git push', 'git push -u origin HEAD', 'git push origin @'])
def test_bare_push_is_blocked_on_main(command):
    assert 'current branch' in check(command, lambda d=None: 'main')


def test_home_directory_is_expanded():
    seen = []
    check('git -C ~/x push', lambda d=None: seen.append(d) or 'main')
    assert seen == [str(Path.home() / 'x')]


def test_named_branch_push_is_allowed_on_main():
    assert check('git push -u origin feat/x', lambda d=None: 'main') is None


def test_segments_respect_quotes_and_redirects():
    assert segments('git commit -m "a; b && c" && pytest 2>&1 | tail') == [
        ['git', 'commit', '-m', 'a; b && c'], ['pytest', '2>&1'], ['tail']]


@pytest.mark.parametrize('stdin, code', [
    (json.dumps({'tool_input': {'command': 'git push origin main'}}), 2),
    (json.dumps({'tool_input': {'command': 'git status'}}), 0),
    ('not json', 2),
])
def test_hook_exit_codes(stdin, code):
    r = subprocess.run([sys.executable, Path(__file__).with_name('guard.py')],
                       input=stdin, capture_output=True, text=True)
    assert r.returncode == code
    assert bool(r.stderr) == (code == 2)
