#!/usr/bin/env python3
"""
Check docs/plan/Ledger.md against the rules at its top.

--prs also asks gh which task branches are merged, so a missed tick is caught.
"""
import json
from pathlib import Path
import re
import subprocess
import sys

LEDGER = Path(__file__).resolve().parent.parent / 'docs/plan/Ledger.md'
TASK = re.compile(r'- \[( |x)\] (T-\d{3}) ')
DATE = r'\d{4}-\d{2}-\d{2}'


def parse(text):
    """Return (tasks, errors); a task is (id, done, section, line)."""
    tasks, errors, section = [], [], ''
    for line in text.splitlines():
        if line.startswith('## '):
            section = line[3:].strip()
        # Anything checkbox-shaped is a task; "- [[ADR...]]" links are not.
        if not re.match(r'\s*[-*+]\s*\[[^\[]?\]', line):
            continue
        m = TASK.match(line)
        if m:
            tasks.append((m[2], m[1] == 'x', section, line))
        else:
            errors.append(f'bad task line: {line}')
    return tasks, errors


def check(text):
    tasks, errors = parse(text)
    seen = set()
    for tid, done, section, line in tasks:
        if tid in seen:
            errors.append(f'{tid}: id used twice')
        seen.add(tid)
        if done:
            if section != 'Done':
                errors.append(f'{tid}: done but in "{section}"')
            if not re.search(rf'✅ {DATE}|\bCancelled {DATE}', line):
                errors.append(f'{tid}: done without "✅ YYYY-MM-DD"')
            if not re.search(r'\]\(https?://|\[\[', line):
                errors.append(f'{tid}: done without a PR link or [[note]]')
        else:
            if section == 'Done':
                errors.append(f'{tid}: open but in "Done"')
            if not re.search(r'#(me|agent)\b', line):
                errors.append(f'{tid}: open without #me or #agent')
    now = sum(1 for _, done, section, _ in tasks
              if section == 'Now' and not done)
    if now > 3:
        errors.append(f'"Now" has {now} open tasks (max 3)')
    return errors


def check_merged(text, prs):
    """Flag a merged task branch whose open task does not name the PR."""
    still_open = {t[0]: t[3] for t in parse(text)[0] if not t[1]}
    errors = []
    for pr in prs:
        number, branch = pr['number'], pr['headRefName']
        m = re.search(r'/t-(\d{3})\b', branch, re.I)
        line = m and still_open.get(f'T-{m[1]}')
        if line and not re.search(rf'(#|pull/){number}\b', line):
            errors.append(f'T-{m[1]}: PR #{number} ({branch}) is merged but '
                          'the task is open and its line does not name the PR')
    return errors


def main():
    text = LEDGER.read_text(encoding='utf-8')
    errors = check(text)
    if '--prs' in sys.argv:
        # shortcut: the newest 500 merged PRs only.
        out = subprocess.run(
            ['gh', 'pr', 'list', '--state', 'merged', '--limit', '500',
             '--json', 'number,headRefName'],
            cwd=LEDGER.parent, check=True, stdout=subprocess.PIPE, text=True)
        errors += check_merged(text, json.loads(out.stdout))
    for e in errors:
        print(f'FAIL {e}')
    if errors:
        return 1
    print('Ledger: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
