---
name: cpu-memory-guard
description: Keeps Claude Code from maxing out the user's CPU, GPU and memory. Use it before any heavy or repetitive local work - browser automation over several pages (agent-browser screenshots, audits, accessibility/contrast/SEO sweeps), long builds, test suites, image/video/PDF generation, crawls, batch scripts, parallel subagents or background jobs - and whenever the user says the computer is slow, freezing, the fan is loud, or that Claude, the antivirus (Microsoft Defender / MsMpEng), the terminal (Warp) or a sync client (kDrive, OneDrive, Dropbox) is using all the CPU, GPU or RAM, or asks which session or app is to blame. Provides a machine-wide queue (scripts/queue.py) that runs one heavy job at a time at low priority, a Windows diagnosis (scripts/diagnose.ps1), browser limits, and the rules to follow.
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

## Diagnose a slow machine

The culprit is often not one heavy job but **many tiny processes**: each launch costs CPU and the antivirus checks it, so
the antivirus tops the list while the cause is whoever keeps launching. A process list alone does not show that.

1. **Measure, do not guess.** On Windows, run the read-only script (30 s, no admin needed):
   ```bash
   powershell -NoProfile -ExecutionPolicy Bypass -File <skill-dir>/scripts/diagnose.ps1
   ```
   It prints CPU now and since each process started, new processes per minute by owner (with the Claude Code session
   name), the most repeated commands, and which sessions work inside a cloud-synced folder.
   Do not use `Get-Process` for this: without admin rights it leaves out Microsoft Defender. The `CPU` column there is
   seconds accumulated since the process started, not current use.
2. **Do not add load while measuring.** No recursive `find` or `Get-ChildItem` over code or synced folders, and stop any
   background command of your own that is still running.
3. **Read the result with this table**, then tell the user the cause, the evidence and the fix, biggest gain first.

| What you see | Likely cause | Fix to propose |
| --- | --- | --- |
| Antivirus high and many new processes per minute | Process churn | Cut the launches (next rows). Do not start with exclusions |
| The terminal repeats `git diff --shortstat`, `git branch`, `git symbolic-ref` | Git chips in the prompt or agent toolbar, refreshed in every tab, idle ones and folders without git included | Hide those chips and close idle tabs. In Warp: *Settings > Agents > Third party CLI agents > Toolbar layout*, remove the git branch and diff chips; then in `settings.toml` (back it up) set `show_diff_stats = false` and `compact_subtitle = "working_directory"` under `[appearance.vertical_tabs]`, and `show_code_review_diff_stats = false` under `[code.editor]`. This cuts most of the launches, not all |
| A Claude session repeats `bash`, `python` or `cmd` | Hooks on every tool call (`PreToolUse`/`PostToolUse` with `*`) and the status line | Remove hooks whose target file no longer exists (they still start a shell each time), narrow the matchers, and make the status line one process that does not start others |
| A sync client keeps a core busy or uses a lot of RAM | Too many synced items, or a sync that is stuck | See below |
| A small always-on app with a high "SinceStart%" | Expensive polling on a timer | Time each periodic function before changing anything: the visible animation is rarely the cause. In .NET, `Process.TotalProcessorTime` and `Refresh()` over all processes cost seconds of CPU per pass; take one system snapshot instead |
| Many Claude sessions open | Each one starts its own MCP servers and status line | Close the ones that are finished; `claude --resume` brings them back |

### Code does not belong in a synced folder

Suggest moving code projects out of kDrive, OneDrive, Dropbox, Google Drive or iCloud when a session works inside one, or
when the sync client uses CPU or RAM. `node_modules`, `.next`, `target`, `.git` and caches add hundreds of thousands of
small files; the client tracks every one, and the cost depends on the **number of items, not the gigabytes**. Use a local
folder (`C:\dev`, `~/dev`) with git and a remote as the backup. Before moving or deleting anything:

- Get the user's OK, and check that each repo is pushed and that untracked files (`.env`) are saved.
- Check whether hooks, scheduled tasks or scripts point to the old path.
- Cloud-only files download when they are moved. Check their size and the free disk space.
- Let one large deletion finish syncing before the next. If the client stays in the same step for hours, read its log and
  have the user quit it from the tray and reopen it; do not kill it.

### Microsoft Defender

- `ScanAvgCPULoadFactor` is for scheduled scans. Do not present it as a limit for real-time protection.
- Never turn off real-time protection, and never exclude shells or interpreters (`powershell.exe`, `bash.exe`, `node.exe`,
  `python.exe`): that is what malware uses.
- If it is still high once the launches are down, the user can record what it scans, in an admin PowerShell:
  `New-MpPerformanceRecording -RecordTo C:\defender.etl`, then
  `Get-MpPerformanceReport -Path C:\defender.etl -TopProcesses 10 -TopFiles 10`. Any exclusion is the user's decision:
  one narrow folder, with the loss of protection explained.

### macOS and Linux

```bash
ps -Ao pid,pcpu,pmem,comm -r | head -n 11      # macOS; on Linux: ps -eo pid,pcpu,pmem,comm --sort=-pcpu | head
pgrep -fl agent-browser
```
GPU (NVIDIA): `nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv`

### Close the loop

Measure again with the same script after each fix and report before and after. If the cause was not in the table, propose
adding it to this skill, without names, paths or data from the user's machine.
