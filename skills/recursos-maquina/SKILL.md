---
name: recursos-maquina
description: Keeps Claude Code from saturating the user's machine (CPU, GPU, RAM). Use it before any heavy or repetitive local work - browser automation over several pages (agent-browser screenshots, audits, axe/contrast/SEO sweeps), builds, test suites, image/video/PDF generation, crawls, batch scripts, parallel subagents or background jobs - and whenever the user complains the computer is slow, the fan is loud, or "estás usando toda la GPU/CPU". Gives the queue (cola.py), the browser limits and the rules for running work one heavy task at a time at low priority.
---

# Recursos de la máquina

Portátil del usuario: 12 hilos, 16 GB de RAM y RTX 3050. Sigue trabajando mientras Claude trabaja, y varias sesiones de Claude
pueden correr a la vez. Ninguna sesión debe llevar la CPU o la GPU al 100 %.

## Qué está activo siempre (no hay que hacer nada)

- **Chrome de agent-browser sin GPU y con «reducir movimiento»**: `AGENT_BROWSER_ARGS=--disable-gpu,--force-prefers-reduced-motion`
  en el `env` de `~/.claude/settings.json`. No hay WebGL ni vídeos en marcha, y las animaciones CSS respetan la preferencia.
  Si una tarea necesita ver WebGL o el movimiento real, ábrela en una sesión aparte con
  `AGENT_BROWSER_ARGS= agent-browser --session anim open …`, revisa lo justo y ciérrala.
- **Hook `guard.mjs`** (PreToolUse, Bash): bloquea abrir una tercera sesión de agent-browser y los bucles con agent-browser
  fuera de la cola. El límite se cambia con `CLAUDE_MAX_BROWSER_SESSIONS`.

## Reglas

1. **Una tarea pesada a la vez, con prioridad baja.** Builds largos, recorridos de muchas páginas, crawls, generación de medios
   o suites de tests van por la cola:
   ```bash
   python ~/.claude/skills/recursos-maquina/scripts/cola.py --name "contraste 100 páginas" -- bash /ruta/script.sh
   python ~/.claude/skills/recursos-maquina/scripts/cola.py --status   # quién ocupa la cola
   ```
   La cola es de toda la máquina: si otra sesión está ocupándola, el comando espera su turno.
   El comando corre con prioridad «por debajo de lo normal» y sus hijos la heredan, así que el resto de programas va primero.
   `--slots 2` permite dos tareas a la vez: úsalo solo con tareas ligeras.
2. **Muestrear antes que barrer.** Revisa una página por plantilla, no todas: home, una de servicio, una legal, un artículo…
   Recorre la web entera solo si el usuario lo pide o si una comprobación automática lo exige. En ese caso, va por la cola.
3. **Navegador: una sesión, reutilizada y cerrada.** Usa la misma `--session` en toda la tarea y ciérrala al terminar
   (`agent-browser --session X close`). Nunca dejes sesiones abiertas al acabar el turno. Para comprobarlo:
   `agent-browser session list`. Las capturas, de la ventana visible o recortadas; `--full` solo si hace falta.
4. **Servidores locales**: un único `astro preview` / `npm run dev` por proyecto. Páralo al terminar.
   En Windows: `Get-CimInstance Win32_Process -Filter "Name='node.exe'"` + `CommandLine` para encontrarlo.
5. **Subagentes y trabajos en segundo plano**: como máximo dos a la vez si hacen trabajo pesado en local.
   Lo que sea solo lectura o red no cuenta.
6. **Si el usuario dice que va lento**: para lo pesado al momento (cierra las sesiones de navegador, mata el proceso), dilo en una
   línea y sigue con la tarea por la cola o con menos páginas.

## Diagnóstico rápido (Windows)

```powershell
# Procesos que más CPU han gastado
Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 Name,Id,CPU,@{n='RAM MB';e={[int]($_.WS/1MB)}}
# Chrome lanzados por agent-browser
Get-Process chrome -ErrorAction SilentlyContinue | Where-Object Path -like '*agent-browser*'
# Uso de GPU por proceso (NVIDIA)
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
```

## Mantenimiento

Repo: `C:\dev\recursos-maquina` (enlazado en `~/.claude/skills/recursos-maquina`).
Tests: `python scripts/test_cola.py` y `node scripts/guard.test.mjs`. Si algo se queda corto, mejóralo aquí, no lo rodees.
