"""Tests for queue.py: python test_queue.py (no dependencies)."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
env = dict(os.environ, LOCALAPPDATA=tempfile.mkdtemp())
PY = sys.executable
QUEUE = str(HERE / 'queue.py')
SLEEP = [PY, '-c', 'import time; time.sleep(1.5)']

# 1. Returns the command's exit code
r = subprocess.run([PY, QUEUE, '--', PY, '-c', 'import sys; sys.exit(3)'], env=env)
assert r.returncode == 3, r.returncode

# 2. One slot: two jobs run one after the other (~3 s); two slots: in parallel (~1.5 s)
for slots, lo, hi in ((1, 2.9, 6), (2, 1.4, 2.8)):
    t = time.monotonic()
    ps = [subprocess.Popen([PY, QUEUE, '--slots', str(slots), '--', *SLEEP], env=env, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    errs = [p.communicate()[1] for p in ps]
    dt = time.monotonic() - t
    assert lo <= dt <= hi, (slots, dt)
    assert ('waiting for its turn' in ''.join(errs)) == (slots == 1), errs

# 3. The command inherits the low priority
if os.name == 'nt':
    code = ('import ctypes; k=ctypes.windll.kernel32; '
            'k.GetCurrentProcess.restype=ctypes.c_void_p; k.GetPriorityClass.argtypes=[ctypes.c_void_p]; '
            'print(hex(k.GetPriorityClass(k.GetCurrentProcess())))')
    out = subprocess.run([PY, QUEUE, '--', PY, '-c', code], env=env, capture_output=True, text=True).stdout.strip()
    assert out == '0x4000', out  # BELOW_NORMAL_PRIORITY_CLASS
else:
    out = subprocess.run([PY, QUEUE, '--', PY, '-c', 'import os; print(os.nice(0))'], env=env, capture_output=True, text=True).stdout.strip()
    assert int(out) >= 10, out

# 4. --status with nothing running
out = subprocess.run([PY, QUEUE, '--status'], env=env, capture_output=True, text=True).stdout.strip()
assert out == 'queue empty', out
print('queue ok')
