# Host note: Antigravity

## Install

First install only: copy the `smart-delegate-dynamic` folder to the shared `~/.agents/skills/` directory or your host’s configured skill directory, then run:

```bash
python3 <that folder>/scripts/worker.py doctor
```

For updates, use the distribution installer with the same host and selection and the `--update` flag. Back up custom settings first. Keep your own roles outside the skill folder and set `SD_ROLES_FILE` to that file.

Antigravity's skills location and invocation settings were not verified when this was written. The frontmatter key `allowed-tools` is Claude Code's and may be ignored here. The description asks for the skill to run only when you invoke it or ask for it by name.

## Launching workers

- Run each worker as a terminal command in the background and wait for it to exit.
- Each orchestrating session has its own pool of workers; `worker.py status` shows how many. This harness's session ID is not known to the launcher, so it tells sessions apart by the harness process. Run `worker.py status` twice before the first launch: if the two runs do not show the same pool ID, or show the shared pool, pass `--pool` with one name for the session on every `run`.
- From Windows through `wsl.exe`, or from a sandbox, always pass `--pool NAME`: one name for the session, the same on every `run` and `status`, never a new one for each job. Without a name such a session uses one pool shared with every other session that could not be told apart.
- For more jobs than the pool holds, start each as its own background command with `--wait-for-slot SECONDS`; do not write a queue, and never wait on another job by looking for its process. Read receipts or `worker.py status`, not process lists, to learn what is running.
- Headless Antigravity defaults to a mode that approves workspace edits. That affects you as orchestrator, not the workers: the launcher pins each worker's mode itself.
- Do not use `/swarm` or Antigravity's own sub-agents for work this skill is coordinating. Only the launcher starts workers, so the worker limit and the attempt count stay accurate.

## Edits

As orchestrator, delegate realistic visualization implementation to `write-realism` (Astra), other existing code to `write`, and general new scratch builds to `build-new`. Do not edit code yourself. For review use the actual author vendor, including `--author-vendor openai` for `write-realism`.

## Where workers may run

If the launcher blocks a run with "Project rule", the owner has closed that folder to workers or it holds something they must not be given. Make a separate copy of the code that meets the rule and pass that as `--cwd`. `worker.py doctor` says where the rules file is; only the owner edits it.
