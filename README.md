# 🧯 CPU & Memory Guard for Claude Code

**Claude Code making your computer slow? This skill stops it from maxing out your CPU, GPU and memory.**

A skill and plugin for Claude Code. Heavy jobs wait in a machine-wide queue and run at low priority, browser automation runs without the GPU, a hook caps how many headless Chrome sessions can be open at once, and Claude follows simple rules: sample one page per template instead of sweeping a whole site, reuse one browser session and close it.

[English](#why) · [Español](#-en-español) · [Website](https://agenciarse.com/en/claude-skills/cpu-memory-guard/)

## Why

Claude Code is fast because it does not wait for you. That is also why it can bring a laptop to its knees:

- An accessibility or SEO check that opens 100 pages one after another in headless Chrome, each with its WebGL scene and autoplaying video, keeps the **GPU at 100 %** for minutes.
- Two Claude Code sessions each start a build, a test suite and a browser at the same time, and the **CPU and memory** run out. Your editor freezes and the fan never stops.
- Browser sessions are left open after the task ends, and the memory never comes back.

We built this after exactly that happened on our own machine during a dark-mode review of our website. Searches like *claude code slow*, *claude code memory usage* or *claude code high cpu* show we are not the only ones.

## What it does

| Piece | What it does | Enforced by |
| --- | --- | --- |
| `queue.py` | Machine-wide queue: one heavy job at a time across **all** Claude Code sessions, at *below normal* priority (nice 10 on macOS/Linux), inherited by child processes. Slots are OS file locks, so a crashed job frees its slot. | The skill tells Claude to use it; the hook forces it for browser loops |
| `guard.mjs` | PreToolUse hook on Bash. Blocks opening a 3rd agent-browser session and agent-browser loops that run outside the queue, and tells Claude what to do instead. | Claude Code (deterministic) |
| `AGENT_BROWSER_ARGS` | Headless Chrome without GPU and with *prefers-reduced-motion*, so pages stop their animations and autoplaying video. | Your `settings.json` |
| `diagnose.ps1` | Windows, read-only, no admin: CPU per process (Microsoft Defender included), new processes per minute by app and by Claude Code session, and sessions working inside a cloud-synced folder. Finds the slowdowns caused by thousands of tiny processes. | The skill tells Claude to run it when you say the machine is slow |
| `SKILL.md` | Rules: one heavy job at a time, sample before you sweep, one browser session reused and closed, one dev server per project, at most two heavy subagents, stop at once if you say the machine is slow. | Claude |

The hook only acts on Bash commands that contain `agent-browser`. Everything else passes through untouched. If it cannot read the session list, it never blocks.

## Install

### Claude Code, as a plugin (skill + hook)

```text
/plugin install cpu-memory-guard --marketplace agenciaRSE/cpu-memory-guard
```

On Claude Code older than 2.1.275:

```text
/plugin marketplace add agenciaRSE/cpu-memory-guard
/plugin install cpu-memory-guard@cpu-memory-guard
```

### Lean browser (recommended if you use agent-browser)

Add this to `~/.claude/settings.json` (merge it with your existing `env`):

```json
{
  "env": {
    "AGENT_BROWSER_ARGS": "--disable-gpu,--force-prefers-reduced-motion"
  }
}
```

It applies when a browser session starts, so close open sessions (`agent-browser close --all`) or start a new Claude Code session.

### By hand

1. Copy `skills/cpu-memory-guard` into `~/.claude/skills/`.
2. Add the hook to `~/.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          { "type": "command", "command": "node ~/.claude/skills/cpu-memory-guard/scripts/guard.mjs", "timeout": 15 }
        ]
      }
    ]
  }
}
```

On Windows, use full paths with forward slashes, for example `"C:/Program Files/nodejs/node.exe" "C:/Users/you/.claude/skills/cpu-memory-guard/scripts/guard.mjs"`.

3. Optional: add a line to your global `~/.claude/CLAUDE.md` so every session loads the skill before heavy work:

```markdown
Before heavy or repetitive local work (browser automation over several pages, long builds, crawls, media generation,
parallel subagents), load the `cpu-memory-guard` skill and run heavy jobs through its queue.
```

## Use

You do not need to do anything: Claude loads the skill when a task is heavy or when you say the computer is slow. You can also run the queue yourself:

```bash
# Wait for a free slot, then run at low priority
python ~/.claude/skills/cpu-memory-guard/scripts/queue.py --name "full build" -- npm run build

# Who holds the queue right now
python ~/.claude/skills/cpu-memory-guard/scripts/queue.py --status
```

On Windows, find out what is slowing the machine down (30 seconds, changes nothing):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.claude\skills\cpu-memory-guard\scripts\diagnose.ps1"
```

When the queue is busy you see `[queue] 1 slot(s) busy; "full build" is waiting for its turn...` and the command starts as soon as the other job ends.

## Settings

| Variable | Default | Effect |
| --- | --- | --- |
| `CLAUDE_QUEUE_SLOTS` | `1` | Jobs that can run at the same time (`--slots` overrides it per call) |
| `CLAUDE_MAX_BROWSER_SESSIONS` | `2` | agent-browser sessions the hook allows open at once |
| `AGENT_BROWSER_ARGS` | — | Chrome launch flags for agent-browser. Leave it empty for one session when you need to see WebGL or real motion: `AGENT_BROWSER_ARGS= agent-browser --session motion open …` |

## Requirements

- Claude Code.
- Python 3 for the queue (standard library only).
- Node.js 18 or later for the hook.
- [agent-browser](https://github.com/vercel-labs/agent-browser) only for the browser limits. Without it, the queue and the rules still work.
- Windows, macOS and Linux. Tested on Windows 11.

## Privacy

Nothing leaves your machine. `queue.py` writes small lock files to `%LOCALAPPDATA%\claude-queue` (Windows) or `~/.cache/claude-queue`. `guard.mjs` only reads the command Claude is about to run and, for `agent-browser` commands, runs `agent-browser session list`. `diagnose.ps1` reads the process list and the session names in `~/.claude/sessions`, and only prints to the screen.

## Tests

```bash
python skills/cpu-memory-guard/scripts/test_queue.py
node skills/cpu-memory-guard/scripts/guard.test.mjs
```

## 🇪🇸 En español

**¿Claude Code te deja el ordenador lento? Esta skill evita que sature la CPU, la GPU y la memoria.**

Las tareas pesadas esperan en una cola común a todas las sesiones de Claude Code y se ejecutan con prioridad baja. El Chrome de agent-browser funciona sin GPU y con «reducir movimiento». Un hook impide abrir más de dos sesiones de navegador a la vez y bloquea los bucles que abren muchas páginas fuera de la cola. Además, Claude revisa una página por plantilla en lugar de la web entera. En Windows, `diagnose.ps1` dice qué frena el equipo: CPU por proceso (incluido Microsoft Defender), procesos nuevos por minuto, qué sesión de Claude Code los lanza y qué proyectos están dentro de una carpeta sincronizada.

Instalación:

```text
/plugin install cpu-memory-guard --marketplace agenciaRSE/cpu-memory-guard
```

Y en `~/.claude/settings.json`, la variable `AGENT_BROWSER_ARGS` del apartado [Lean browser](#lean-browser-recommended-if-you-use-agent-browser). Más detalles en la [web](https://agenciarse.com/skills-claude/cpu-memory-guard/).

---

Built and maintained by [AGENCIA RSE](https://agenciarse.com), a WordPress and custom software studio in A Coruña, Spain. MIT licence.
