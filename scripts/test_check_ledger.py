from check_ledger import check, check_merged
import pytest

DONE = '- [x] T-001 Thing ✅ 2026-11-21 [PR #1](https://x/pull/1)'


def ledger(now='', done=DONE):
    return (f'# Ledger\n## Now\n{now}\n## Next\n- [ ] T-100 Pass #agent\n'
            f'## Done\n{done}\n## Decisions\n- [[ADR-001 Process]]\n')


def test_well_formed_ledger_passes():
    assert check(ledger()) == []


@pytest.mark.parametrize('now, done, expected', [
    ('', f'{DONE}\n{DONE}', 'T-001: id used twice'),
    ('', '- [x] T-001 Thing [PR](https://x/pull/1)', 'without "✅'),
    ('', '- [x] T-001 Thing ✅ 2026-11-21', 'without a PR link'),
    ('', '- [ ] T-002 Open #agent', 'T-002: open but in "Done"'),
    (DONE, '', 'T-001: done but in "Now"'),
    ('- [ ] T-003 No owner', DONE, 'T-003: open without #me or #agent'),
    ('- [ ] T3 typo #agent', DONE, 'bad task line'),
    ('- [ ]T-003 no space #agent', DONE, 'bad task line'),
    ('  - [ ] T-003 indented #agent', DONE, 'bad task line'),
    ('* [ ] T-003 star bullet #agent', DONE, 'bad task line'),
    ('\n'.join(f'- [ ] T-01{i} a #agent' for i in range(4)), DONE,
     '"Now" has 4 open tasks'),
])
def test_each_rule_fails_on_its_own_break(now, done, expected):
    errors = check(ledger(now, done))
    assert len(errors) == 1, errors
    assert expected in errors[0]


def test_cancelled_task_needs_no_tick():
    line = '- [x] T-005 Old #agent Cancelled 2026-11-21: see [[ADR-001]]'
    assert check(ledger(done=line)) == []


@pytest.mark.parametrize('task, number, branch, flagged', [
    ('Pass', 60, 'feat/t-100-x', True),
    ('Pass (PR #60, partial)', 60, 'feat/t-100-x', False),
    ('Pass (PR #60)', 6, 'feat/t-100-x', True),
    ('Pass', 1, 'feat/t-001-thing', False),
    ('Pass', 61, 'docs/session-2026-12-26', False),
])
def test_merged_branch_with_open_task(task, number, branch, flagged):
    text = ledger().replace('Pass', task)
    prs = [{'number': number, 'headRefName': branch}]
    assert bool(check_merged(text, prs)) == flagged
