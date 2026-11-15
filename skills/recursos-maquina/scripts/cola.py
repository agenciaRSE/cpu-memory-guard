#!/usr/bin/env python3
"""Cola global para tareas pesadas de Claude Code: una a la vez en toda la maquina y con prioridad baja.

Uso:
    python cola.py [--slots N] [--name ETIQUETA] -- <comando> [args...]
    python cola.py --status

- Todas las sesiones de Claude comparten los mismos huecos (ficheros de bloqueo en %LOCALAPPDATA%\\claude-cola).
  Si estan ocupados, el comando espera su turno en vez de competir por CPU/GPU.
- El comando corre con prioridad "por debajo de lo normal" (Windows) o nice 10 (Unix); los procesos hijos la heredan.
- El bloqueo es del sistema operativo: si el proceso muere, el hueco se libera solo.
- Devuelve el codigo de salida del comando.
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

DIR = Path(os.environ.get('LOCALAPPDATA') or Path.home() / '.cache') / 'claude-cola'
BELOW_NORMAL = 0x00004000  # BELOW_NORMAL_PRIORITY_CLASS


def try_lock(f):
    """Bloqueo exclusivo no bloqueante del primer byte del fichero. True si se consigue."""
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
    """Espera hasta ocupar uno de los `slots` huecos. Devuelve (fichero abierto, indice)."""
    DIR.mkdir(parents=True, exist_ok=True)
    told = False
    start = time.monotonic()
    while True:
        for i in range(slots):
            f = open(DIR / f'slot-{i}.lock', 'a+')
            if try_lock(f):
                (DIR / f'slot-{i}.info').write_text(f'{os.getpid()} {time.strftime("%H:%M:%S")} {label}\n', encoding='utf-8')
                if told:
                    print(f'[cola] turno tras {time.monotonic() - start:.0f} s', file=out)
                return f, i
            f.close()
        if not told:
            print(f'[cola] {slots} hueco(s) ocupado(s); «{label}» espera su turno...', file=out)
            told = True
        time.sleep(poll)


def status():
    if not DIR.exists():
        return 'cola vacia'
    lines = []
    for info in sorted(DIR.glob('slot-*.info')):
        f = open(info.with_suffix('.lock'), 'a+')
        busy = not try_lock(f)
        f.close()
        if busy:
            lines.append(f'{info.stem}: {info.read_text(encoding="utf-8").strip()}')
    return '\n'.join(lines) or 'cola vacia'


def run(cmd, slots=1, label=None):
    label = label or ' '.join(cmd)[:60]
    lock, _ = acquire(slots, label)
    try:
        kw = {'creationflags': BELOW_NORMAL} if os.name == 'nt' else {'preexec_fn': lambda: os.nice(10)}
        # shell=True en Windows para que resuelva npm/npx (.cmd) igual que la terminal
        return subprocess.call(subprocess.list2cmdline(cmd) if os.name == 'nt' else cmd, shell=os.name == 'nt', **kw)
    finally:
        lock.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--slots', type=int, default=int(os.environ.get('CLAUDE_COLA_SLOTS', 1)))
    ap.add_argument('--name')
    ap.add_argument('--status', action='store_true')
    ap.add_argument('cmd', nargs=argparse.REMAINDER)
    a = ap.parse_args()
    if a.status:
        print(status())
        return 0
    cmd = a.cmd[1:] if a.cmd[:1] == ['--'] else a.cmd
    if not cmd:
        ap.error('falta el comando tras --')
    return run(cmd, max(1, a.slots), a.name)


if __name__ == '__main__':
    sys.exit(main())
