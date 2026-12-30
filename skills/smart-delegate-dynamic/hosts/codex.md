# Host note: Codex

## Install

First install only, when `~/.agents/skills/smart-delegate-dynamic` does not exist yet:

```bash
mkdir -p ~/.agents/skills
cp -r smart-delegate-dynamic ~/.agents/skills/
python3 ~/.agents/skills/smart-delegate-dynamic/scripts/worker.py doctor
```

For updates, use the distribution installer with the same host and selection and the `--update` flag. Back up custom settings first. Keep your own roles outside the skill folder and set `SD_ROLES_FILE` to that file.

The frontmatter key `allowed-tools` is Claude Code's. Codex's own invocation settings for a skill were not verified when this was written. The description asks for the skill to run only when you invoke it or ask for it by name; if your Codex version has a stricter setting and you want one, add it in the format it expects.

## Launching workers

- The launcher path is `~/.agents/skills/smart-delegate-dynamic/scripts/worker.py`.
- The launcher writes run records in the `sd-workers` directory under the home cache and starts other CLIs, so the orchestrating Codex session needs permission to run that command outside a read-only sandbox.
- Run each worker as a background command and wait for it to exit.
- Each orchestrating session has its own pool of workers; `worker.py status` shows how many. The launcher tells sessions apart by `CODEX_THREAD_ID` or `CODEX_SESSION_ID` where one is exported, and otherwise by the harness process. Run `worker.py status` twice before the first launch: if the two runs do not show the same pool ID, or show the shared pool, pass `--pool` with one name for the session on every `run`.
- From Windows through `wsl.exe`, or from a sandbox, always pass `--pool NAME`: one name for the session, the same on every `run` and `status`, never a new one for each job. On Windows, `CODEX_THREAD_ID` is not forwarded to Ubuntu automatically, so the launcher does not see it there. Without a name such a session uses one pool shared with every other session that could not be told apart.
- For more jobs than the pool holds, start each as its own background command with `--wait-for-slot SECONDS`; do not write a queue, and never wait on another job by looking for its process. Read receipts or `worker.py status`, not process lists, to learn what is running.

## No direct edits

As orchestrator, delegate realistic visualization implementation to `write-realism` (Astra), other existing code to `write`, and general new scratch builds to `build-new`. Do not edit code yourself. For review use the actual author vendor, including `--author-vendor openai` for `write-realism`.

You still coordinate, run checks and reproductions, write briefs and records, and talk to the user.

## Where workers may run

If the launcher blocks a run with "Project rule", the owner has closed that folder to workers or it holds something they must not be given. Make a separate copy of the code that meets the rule and pass that as `--cwd`. `worker.py doctor` says where the rules file is; only the owner edits it.
