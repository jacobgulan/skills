# Host note: Claude Code

## Install

First install only, when `~/.claude/skills/smart-delegate-dynamic` does not exist yet:

```bash
mkdir -p ~/.claude/skills
cp -r smart-delegate-dynamic ~/.claude/skills/
python3 ~/.claude/skills/smart-delegate-dynamic/scripts/worker.py doctor
python3 -B ~/.claude/skills/smart-delegate-dynamic/scripts/test_worker.py
```

Start a new session, then invoke `/smart-delegate-dynamic`, typed in full.

For updates, use the distribution installer with the same host and selection and the `--update` flag. Back up custom settings first. Keep your own roles outside the skill folder and set `SD_ROLES_FILE` to that file.

- **Keep one copy per machine, as a plain skill folder.** A copy installed as a plugin answers to `/smart-delegate-dynamic:smart-delegate-dynamic`, and that name runs only where the plugin is installed. A desktop app on Windows can offer it in its menu for a session that runs in WSL, where it does nothing.
- **The model can load the skill when you ask for it by name.** That covers a typed command that did not run. The description tells it not to start the skill unasked; nothing else holds it back.
- **A line for your project instructions or handoff prompts,** since a skill that has not loaded cannot speak for itself: "This work uses smart-delegate-dynamic. If it is not loaded, load it by name. If that fails, say so in your first message before delegating anything."

## Launching workers

- The launcher path is `${CLAUDE_SKILL_DIR}/scripts/worker.py`. The skill's frontmatter pre-approves that command.
- Run each worker with the Bash tool in the background and wait for the completion notice. Do not poll.
- Claude workers are started through `claude -p`, not the Agent tool, so the same skill works from other harnesses. Do not also spawn native subagents for the same assignment.

Use `write-realism` (Astra) for realistic visualization implementation and `--author-vendor openai` for review of that work.

## More jobs than the pool holds, and waiting

- The launcher runs a set number of workers at once for this session; `worker.py status` shows the number. Other sessions have a pool of their own, told apart by the session ID Claude Code puts in each command. To run more, start each one as its own background command with `--wait-for-slot SECONDS` (for example 3600). It waits for a free slot, and each job still gives its own completion notice. Jobs waiting for a slot start in no particular order.
- Do not build your own queue or your own waiting. Never start a job that looks for another job's process, by name or by pid, and waits for it. Each background command runs as `bash -c "<the whole command>"`, so the name you search for is in your own command line: the job waits on itself and prints nothing.
- To learn whether a worker is running, finished or was stopped, read its receipt or the `result.json` in its run directory. `worker.py status` lists what is running and waiting now. Do not count processes with `pgrep -f`; it matches your own shell.
- When a session ends or restarts, its background commands are stopped. Workers that were running show `cancelled`. Continue each one with `--resume-run` (Google workers are rerun fresh); this does not use the assignment's follow-up the first time. After a restart, read the receipts before saying that anything is still running.
- If a background command has printed nothing for longer than its work should take, look at it. Silence is not progress.

## Small edits

In this harness the orchestrator is an Anthropic model, so it may make small or tightly coupled edits itself, as SKILL.md describes.

## From a Windows session

The launcher is Linux-only. Call it through WSL with Linux paths:

```powershell
wsl.exe --exec bash -lc 'python3 ~/.claude/skills/smart-delegate-dynamic/scripts/worker.py doctor'
```

From Git Bash, prefix the command with `MSYS_NO_PATHCONV=1`. The frontmatter's pre-approval covers only the direct `python3` form; a `wsl.exe` launch will prompt unless you add a matching rule.

Windows does not forward `CLAUDE_CODE_SESSION_ID` to Ubuntu, so pass `--pool NAME` on every `run` and `status`: one name for the session, never a new one for each job. Do the same from a sandbox where `worker.py status` does not show `CLAUDE_CODE_SESSION_ID`. Without a name such a session uses one pool shared with every other session that could not be told apart.

## Where workers may run

If the launcher blocks a run with "Project rule", the owner has closed that folder to workers or it holds something they must not be given. Make a separate copy of the code that meets the rule and pass that as `--cwd`. `worker.py doctor` says where the rules file is; only the owner edits it.
