// PreToolUse hook (Bash) for cpu-memory-guard: stops what would saturate the machine before it starts.
//  1. At most MAX_SESSIONS agent-browser sessions open at once on the machine (each one is a Chrome).
//  2. Loops that open many pages with agent-browser must run inside queue.py (one heavy job at a time, low priority).
// Exports check() for the tests; as a script it reads the hook JSON from stdin and prints a deny decision or nothing.
import { spawnSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const MAX_SESSIONS = Number(process.env.CLAUDE_MAX_BROWSER_SESSIONS || 2);
const QUEUE = join(dirname(fileURLToPath(import.meta.url)), 'queue.py').replace(/\\/g, '/');

export function sessionOf(cmd) {
  return cmd.match(/--session[ =]([\w-]+)/)?.[1] ?? process.env.AGENT_BROWSER_SESSION ?? 'default';
}

export function activeSessions() {
  const r = spawnSync('agent-browser', ['session', 'list'], { encoding: 'utf8', timeout: 8000, shell: process.platform === 'win32' });
  if (r.status !== 0 || !r.stdout) return null; // no data: never block
  return r.stdout.split('\n').slice(1).map((l) => l.trim()).filter(Boolean);
}

// Returns the reason to block, or null to allow
export function check(cmd, active = undefined) {
  if (!/\bagent-browser\b/.test(cmd)) return null;
  const loop = /\b(for|while)\b[^\n]*(\n|;|\bdo\b)[\s\S]*\bagent-browser\b/.test(cmd);
  if (loop && !/\bqueue\.py\b/.test(cmd))
    return 'agent-browser loop outside the queue. Save it as a script and run it with ' +
      `\`python ${QUEUE} --name <label> -- bash <script>\` (one heavy job at a time, low priority). ` +
      'Check only the pages you need: one per template (cpu-memory-guard skill).';
  if (!/\bagent-browser\b[^|;&\n]*\b(open|goto|navigate|batch)\b/.test(cmd)) return null;
  const list = active === undefined ? activeSessions() : active;
  if (!list) return null;
  const s = sessionOf(cmd);
  if (list.includes(s) || list.length < MAX_SESSIONS) return null;
  return `${list.length} agent-browser sessions are already open (${list.join(', ')}); the limit is ${MAX_SESSIONS}. ` +
    'Reuse one (--session <name>) or close the ones you no longer need: agent-browser --session <name> close.';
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
