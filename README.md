# recursos-maquina

Skill de Claude Code para que las sesiones no saturen la máquina: cola global de tareas pesadas con prioridad baja
(`cola.py`), Chrome de agent-browser sin GPU y un hook que limita las sesiones de navegador (`guard.mjs`).
Detalles en `skills/recursos-maquina/SKILL.md`.

Instalación (Windows, Git Bash):

```bash
ln -s /c/dev/recursos-maquina/skills/recursos-maquina ~/.claude/skills/recursos-maquina
```

y en `~/.claude/settings.json`: `env.AGENT_BROWSER_ARGS = "--disable-gpu,--force-prefers-reduced-motion"` y un hook
PreToolUse con matcher `Bash` que ejecute `node ~/.claude/skills/recursos-maquina/scripts/guard.mjs`.
