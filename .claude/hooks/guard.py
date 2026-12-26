#!/usr/bin/env python3
"""
PreToolUse hook: block git and gh commands that CLAUDE.md forbids.

Exit 2 blocks; the reason goes to Claude. A backstop, not a sandbox: it reads
each command's own words, so a commit message that only mentions a command is
not blocked. Ported from guard.ts in the owner's iso20022-edu project.
"""
import json
import os
import re
import subprocess
import sys


def segments(command):
    """Split on && || ; | and newlines outside quotes; unquote the words."""
    command = command.replace('\\\n', ' ')  # line continuations
    out, words, word, quote = [], [], None, ''
    i = 0
    while i < len(command):
        c = command[i]
        following = command[i + 1:i + 2]
        # 2>&1, <&3 and &> are redirections, not separators
        redirect = c == '&' and (following == '>' or command[i - 1:i] in ('>', '<'))
        if quote:
            if c == quote:
                quote = ''
            else:
                word += c
        elif c in '\'"':
            quote = c
            word = word or ''
        elif c == '#' and word is None:  # a comment, up to the end of the line
            while command[i + 1:i + 2] not in ('', '\n'):
                i += 1
        elif c in '\n;|&' and not redirect:
            if word is not None:
                words.append(word)
            if words:
                out.append(words)
            words, word = [], None
            if following == c:
                i += 1
        elif c.isspace():
            if word is not None:
                words.append(word)
            word = None
        else:
            word = (word or '') + c
        i += 1
    if word is not None:
        words.append(word)
    if words:
        out.append(words)
    return out


def has(args, *flags):
    return any(a in flags or a.startswith(tuple(f'{f}=' for f in flags))
               for a in args)


def short(args, letter):
    return any(re.fullmatch(f'-[a-zA-Z]*{letter}[a-zA-Z]*', a) for a in args)


def current_branch(directory=None):
    where = ['-C', directory] if directory else []
    r = subprocess.run(['git', *where, 'rev-parse', '--abbrev-ref', 'HEAD'],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ''


def check_push(args, directory, branch):
    rest = [a for a in args if not a.startswith('-')]
    if (short(args, 'f') or has(args, '--force', '--force-with-lease')
            or any(a.startswith('+') for a in rest)):
        return 'force-pushes'
    if (short(args, 'd') or has(args, '--delete')
            or any(a.startswith(':') for a in rest)):
        return 'deletes a remote branch'
    if has(args, '--all', '--mirror'):
        return 'pushes every branch, main included'
    if any(a == 'main' or re.search(r':main$|refs/heads/main$', a)
           for a in rest):
        return 'pushes to main'
    if all(a in ('HEAD', '@') for a in rest[1:]) \
            and branch(directory) == 'main':
        return 'pushes to main (current branch)'
    return None


def check_git(words, branch):
    i, directory = 1, None
    while i < len(words) and words[i].startswith('-'):
        if words[i] == '-C':
            directory = os.path.expanduser((words[i + 1:i + 2] or [''])[0])
        i += 2 if words[i] in ('-C', '-c') else 1
    if i >= len(words):
        return None
    sub, args = words[i], words[i + 1:]
    discards = 'discards working-copy changes'
    if sub == 'push':
        return check_push(args, directory, branch)
    if sub == 'branch' and (has(args, '--delete') or short(args, 'd')
                            or short(args, 'D')):
        return 'deletes a branch'
    # shortcut: `git checkout <path>` without `--` looks like a switch, passes.
    if sub == 'checkout' and (has(args, '--', '.', '--force')
                              or short(args, 'f')):
        return discards
    if sub == 'restore' and (not has(args, '--staged', '-S')
                             or has(args, '--worktree', '-W')):
        return discards
    if sub == 'reset' and has(args, '--hard', '--merge', '--keep'):
        return discards
    if sub == 'clean' and (has(args, '--force') or short(args, 'f')):
        return 'deletes untracked files'
    if sub == 'stash' and args[:1] in (['drop'], ['clear']):
        return 'deletes stashed changes'
    return None


def check_gh(words):
    group, sub, args = (words[1:2] or [''])[0], (words[2:3] or [''])[0], \
        words[3:]
    if group == 'pr' and sub in ('merge', 'close'):
        if has(args, '--admin'):
            return 'merges past branch protection'
        if has(args, '--delete-branch') or short(args, 'd'):
            return 'deletes the PR branch'
    if group == 'repo' and sub in ('edit', 'delete', 'rename', 'archive'):
        return 'changes repo settings'
    if group == 'api':
        for word, following in zip(words, words[1:] + ['']):
            flag = re.fullmatch(r'(?:-X|--method)=?(.*)', word)
            method = flag and (flag[1] or following).upper()
            if method in ('DELETE', 'PATCH', 'PUT'):
                return f'changes GitHub state ({method} via gh api)'
    return None


def sleep_seconds(words):
    m = re.fullmatch(r'(\d+(?:\.\d+)?)([smhd]?)', (words[1:2] or [''])[0])
    unit = {'': 1, 's': 1, 'm': 60, 'h': 3600, 'd': 86400}
    return float(m[1]) * unit[m[2]] if m else 0


def check(command, branch=current_branch):
    """Return why the command is forbidden, or None."""
    for segment in segments(command):
        words = list(segment)
        while words and re.match(r'\w+=', words[0]):  # VAR=x cmd
            words.pop(0)
        if not words:
            continue
        name = re.sub(r'\.exe$', '', words[0].split('/')[-1])
        why = None
        if name == 'git':
            why = check_git(words, branch)
        elif name == 'gh':
            why = check_gh(words)
        elif name == 'sleep' and sleep_seconds(words) > 30:
            why = ('sleeps over 30 s (use run_in_background '
                   'or gh pr checks --watch)')
        if why:
            return f'{why}: `{" ".join(segment)}`'
    return None


def main():
    try:
        why = check(json.load(sys.stdin).get('tool_input', {})
                    .get('command', ''))
    except Exception as e:  # a broken guard must not silently allow everything
        print(f'.claude/hooks/guard.py failed ({e}); blocking. Fix the hook.',
              file=sys.stderr)
        return 2
    if why:
        print(f'Blocked by .claude/hooks/guard.py: this {why}. CLAUDE.md '
              "needs the user's OK for it; ask them in chat.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
