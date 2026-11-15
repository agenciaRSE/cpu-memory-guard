---
name: cpu-memory-guard
description: Keeps Claude Code from maxing out the user's CPU, GPU and memory. Use it before any heavy or repetitive local work - browser automation over several pages (agent-browser screenshots, audits, accessibility/contrast/SEO sweeps), long builds, test suites, image/video/PDF generation, crawls, batch scripts, parallel subagents or background jobs - and whenever the user says the computer is slow, freezing, the fan is loud, or that Claude is using all the CPU, GPU or RAM. Provides a machine-wide queue (scripts/queue.py) that runs one heavy job at a time at low priority, browser limits, and the rules to follow.
---

# CPU & Memory Guard

The user keeps working on this machine while Claude works, and several Claude Code sessions may run at once.
No session should push the CPU, GPU or memory to 100 %.

## What may already be enforced

Check `~/.claude/settings.json` (or ask) before assuming:

- **Lean agent-browser Chrome**: `AGENT_BROWSER_ARGS=--disable-gpu,--force-prefers-reduced-motion` in `env`. No GPU,
  no WebGL, and pages that honour reduced motion stop their animations and autoplaying video. When a task really needs
  to see WebGL or the real motion, open a separate session with `AGENT_BROWSER_ARGS= agent-browser --session motion open …`,
  look at what you need and close it.
- **`guard.mjs` hook** (PreToolUse, Bash): blocks opening a third agent-browser session and agent-browser loops that run
  outside the queue. The limit is `CLAUDE_MAX_BROWSER_SESSIONS` (default 2). When it blocks a call, follow its message;
  do not try to get around it.

## Rules

1. **One heavy job at a time, at low priority.** Long builds, sweeps over many pages, crawls, media generation and test
   suites go through the queue (`scripts/queue.py` in this skill's folder):
   ```bash
   python <skill-dir>/scripts/queue.py --name "contrast check, 40 pages" -- bash /path/to/script.sh
   python <skill-dir>/scripts/queue.py --status   # who holds the queue
   ```
   The queue is machine-wide: if another session holds it, the command waits for its turn. The command runs at
   "below normal" priority (nice 10 on macOS/Linux) and its child processes inherit it, so the user's apps come first.
   `--slots 2` lets two jobs run together: use it only for light jobs. Use `python3` where `python` is Python 2 or missing.
2. **Sample before you sweep.** Check one page per template (home, a service page, a legal page, an article…), not every
   page. Go through the whole site only when the user asks for it or an automated check needs it, and then through the queue.
3. **Browser: one session, reused and closed.** Use the same `--session` for the whole task and close it when you finish
   (`agent-browser --session X close`). Never leave sessions open at the end of a turn; `agent-browser session list` shows
   them. Prefer viewport screenshots or crops; use full-page screenshots only when needed.
4. **Local servers**: one `preview`/`dev` server per project at most. Stop it when you are done.
5. **Subagents and background jobs**: at most two at a time when they do heavy local work. Read-only or network-bound
   work does not count.
6. **If the user says the machine is slow**: stop the heavy work at once (close browser sessions, kill the process),
   say so in one line, and carry on through the queue or with fewer pages.

## Quick diagnosis

Windows (PowerShell):
```powershell
Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 Name,Id,CPU,@{n='RAM MB';e={[int]($_.WS/1MB)}}
Get-Process chrome -ErrorAction SilentlyContinue | Where-Object Path -like '*agent-browser*'
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
```
macOS/Linux:
```bash
ps -Ao pid,pcpu,pmem,comm -r | head -n 11      # macOS; on Linux: ps -eo pid,pcpu,pmem,comm --sort=-pcpu | head
pgrep -fl agent-browser
```
