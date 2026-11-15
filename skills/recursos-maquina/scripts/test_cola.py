"""Tests de cola.py: python test_cola.py (sin dependencias)."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
env = dict(os.environ, LOCALAPPDATA=tempfile.mkdtemp())
PY = sys.executable
COLA = str(HERE / 'cola.py')
SLEEP = [PY, '-c', 'import time; time.sleep(1.5)']

# 1. Devuelve el código de salida del comando
r = subprocess.run([PY, COLA, '--', PY, '-c', 'import sys; sys.exit(3)'], env=env)
assert r.returncode == 3, r.returncode

# 2. Con 1 hueco, dos tareas van en serie (~3 s); con 2 huecos, en paralelo (~1,5 s)
for slots, lo, hi in ((1, 2.9, 6), (2, 1.4, 2.8)):
    t = time.monotonic()
    ps = [subprocess.Popen([PY, COLA, '--slots', str(slots), '--', *SLEEP], env=env, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    errs = [p.communicate()[1] for p in ps]
    dt = time.monotonic() - t
    assert lo <= dt <= hi, (slots, dt)
    assert ('espera su turno' in ''.join(errs)) == (slots == 1), errs

# 3. Prioridad baja heredada por el comando (Windows: BELOW_NORMAL = 0x4000)
if os.name == 'nt':
    code = ('import ctypes; k=ctypes.windll.kernel32; '
            'k.GetCurrentProcess.restype=ctypes.c_void_p; k.GetPriorityClass.argtypes=[ctypes.c_void_p]; '
            'print(hex(k.GetPriorityClass(k.GetCurrentProcess())))')
    out = subprocess.run([PY, COLA, '--', PY, '-c', code], env=env, capture_output=True, text=True).stdout.strip()
    assert out == '0x4000', out

# 4. --status sin tareas
out = subprocess.run([PY, COLA, '--status'], env=env, capture_output=True, text=True).stdout.strip()
assert out == 'cola vacia', out
print('cola ok')
