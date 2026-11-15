// Hook PreToolUse (Bash) de recursos-maquina: frena lo que satura la máquina antes de que pase.
//  1. Máximo MAX_SESSIONS sesiones de agent-browser abiertas a la vez en toda la máquina (cada una es un Chrome).
//  2. Bucles que abren muchas páginas con agent-browser deben ir dentro de cola.py (una tarea pesada a la vez, prioridad baja).
// Exporta check() para el test; como script lee el JSON del hook por stdin.
import { spawnSync } from 'node:child_process';

export const MAX_SESSIONS = Number(process.env.CLAUDE_MAX_BROWSER_SESSIONS || 2);

export function sessionOf(cmd) {
  return cmd.match(/--session[ =]([\w-]+)/)?.[1] ?? process.env.AGENT_BROWSER_SESSION ?? 'default';
}

export function activeSessions() {
  const r = spawnSync('agent-browser', ['session', 'list'], { encoding: 'utf8', timeout: 8000, shell: process.platform === 'win32' });
  if (r.status !== 0 || !r.stdout) return null; // sin datos: no bloquear
  return r.stdout.split('\n').slice(1).map((l) => l.trim()).filter(Boolean);
}

// Devuelve el motivo para bloquear, o null si se permite
export function check(cmd, active = undefined) {
  if (!/\bagent-browser\b/.test(cmd)) return null;
  const loop = /\b(for|while)\b[^\n]*(\n|;|\bdo\b)[\s\S]*\bagent-browser\b/.test(cmd);
  if (loop && !/cola\.py/.test(cmd))
    return 'Bucle con agent-browser fuera de la cola. Guárdalo en un script y ejecútalo con ' +
      '`python ~/.claude/skills/recursos-maquina/scripts/cola.py --name <etiqueta> -- bash <script>` ' +
      '(una tarea pesada a la vez, prioridad baja). Revisa solo las páginas necesarias (skill recursos-maquina).';
  if (!/\bagent-browser\b[^|;&\n]*\b(open|goto|navigate|batch)\b/.test(cmd)) return null;
  const list = active === undefined ? activeSessions() : active;
  if (!list) return null;
  const s = sessionOf(cmd);
  if (list.includes(s) || list.length < MAX_SESSIONS) return null;
  return `Ya hay ${list.length} sesiones de agent-browser abiertas (${list.join(', ')}); el límite es ${MAX_SESSIONS}. ` +
    `Reutiliza una (--session <nombre>) o cierra las que no uses: agent-browser --session <nombre> close (o close --all si son todas tuyas).`;
}

if (process.argv[1] && import.meta.url.endsWith(process.argv[1].replace(/\\/g, '/').split('/').pop())) {
  let raw = '';
  process.stdin.on('data', (d) => (raw += d));
  process.stdin.on('end', () => {
    let cmd = '';
    try { cmd = JSON.parse(raw).tool_input?.command ?? ''; } catch { process.exit(0); }
    const reason = check(cmd);
    if (reason) process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: 'deny', permissionDecisionReason: reason } }));
    process.exit(0);
  });
}
