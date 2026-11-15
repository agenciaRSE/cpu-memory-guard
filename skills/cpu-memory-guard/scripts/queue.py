#!/usr/bin/env python3
"""Machine-wide queue for heavy Claude Code jobs: one at a time, at low priority.

Usage:
    python queue.py [--slots N] [--name LABEL] -- <command> [args...]
    python queue.py --status

- Every Claude Code session on the machine shares the same slots (lock files in
  %LOCALAPPDATA%\\claude-queue on Windows, ~/.cache/claude-queue elsewhere). When they are
  taken, the command waits for its turn instead of fighting for CPU and GPU.
- The command runs at "below normal" priority (Windows) or nice 10 (macOS/Linux), and its
  child processes inherit it, so the apps you are using come first.
- The locks are held by the operating system: if the process dies, its slot is freed.
- Exits with the command's exit code. No dependencies beyond the standard library.
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

DIR = Path(os.environ.get('LOCALAPPDATA') or Path.home() / '.cache') / 'claude-queue'
BELOW_NORMAL = 0x00004000  # BELOW_NORMAL_PRIORITY_CLASS


def try_lock(f):
    """Non-blocking exclusive lock on the file's first byte. True if acquired."""
    try:
        if os.name == 'nt':
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def acquire(slots, label, poll=2.0, out=sys.stderr):
    """Wait until one of `slots` slots is free. Returns (open lock file, slot index)."""
    DIR.mkdir(parents=True, exist_ok=True)
    told = False
    start = time.monotonic()
    while True:
        for i in range(slots):
            f = open(DIR / f'slot-{i}.lock', 'a+')
            if try_lock(f):
                (DIR / f'slot-{i}.info').write_text(f'{os.getpid()} {time.strftime("%H:%M:%S")} {label}\n', encoding='utf-8')
                if told:
                    print(f'[queue] started after {time.monotonic() - start:.0f} s', file=out)
                return f, i
            f.close()
        if not told:
            print(f'[queue] {slots} slot(s) busy; "{label}" is waiting for its turn...', file=out)
            told = True
        time.sleep(poll)


def status():
    if not DIR.exists():
        return 'queue empty'
    lines = []
    for info in sorted(DIR.glob('slot-*.info')):
        f = open(info.with_suffix('.lock'), 'a+')
        busy = not try_lock(f)
        f.close()
        if busy:
            lines.append(f'{info.stem}: {info.read_text(encoding="utf-8").strip()}')
    return '\n'.join(lines) or 'queue empty'


def run(cmd, slots=1, label=None):
    label = label or ' '.join(cmd)[:60]
    lock, _ = acquire(slots, label)
    try:
        kw = {'creationflags': BELOW_NORMAL} if os.name == 'nt' else {'preexec_fn': lambda: os.nice(10)}
        # shell=True on Windows so npm/npx (.cmd shims) resolve as they do in a terminal
        return subprocess.call(subprocess.list2cmdline(cmd) if os.name == 'nt' else cmd, shell=os.name == 'nt', **kw)
    finally:
        lock.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--slots', type=int, default=int(os.environ.get('CLAUDE_QUEUE_SLOTS', 1)))
    ap.add_argument('--name')
    ap.add_argument('--status', action='store_true')
    ap.add_argument('cmd', nargs=argparse.REMAINDER)
    a = ap.parse_args()
    if a.status:
        print(status())
        return 0
    cmd = a.cmd[1:] if a.cmd[:1] == ['--'] else a.cmd
    if not cmd:
        ap.error('missing command after --')
    return run(cmd, max(1, a.slots), a.name)


if __name__ == '__main__':
    sys.exit(main())
