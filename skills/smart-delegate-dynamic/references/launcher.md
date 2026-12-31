# Launcher guide

Open the section you need. The routes are under "Where to look" in [SKILL.md](../SKILL.md), which holds the standing rules. Paths such as `scripts/worker.py` are relative to this skill's folder, so use the full path from any other directory. `scripts/worker.py` runs on Linux or WSL with Python's standard library. It installs nothing, never reads credential files, and starts exactly one worker per `run` command.

## Commands

| Command | What it does | Model call |
|---|---|---|
| `status` | Shows who is running and waiting in this orchestrator's pool and in every other pool with live jobs, how this pool was identified, the limits in force and the memory available now | No |
| `memory` | Summarises the memory that measured runs used, by vendor and access, with the floor and what is available now | No |
| `doctor` | Checks each vendor CLI, its version, (for Claude Code) that it has `--safe-mode`, (for Codex) its login and the CLI Astra roles use, and (for Antigravity) the model IDs from `agy models`, display labels dropped. Says where the project rules file is and whether one is present | No |
| `roles` | Prints the role table with each role's limits, which roles can run here, and whether the table is past its review date | No |
| `tier --cwd REPO [--base REF]` | Minimum risk tier from the diff between `REF` and the working tree, and how many of the changed lines are in tests; see "Sizing a change" | No |
| `panel --tier T [--author-vendor V]` | The review seats for that tier and author, and any empty seat | No |
| `scratch --from REPO [--empty]` | Creates a disposable copy for `build-new` and prints its path | No |
| `run --role R --cwd DIR --brief-file F` | Runs one worker | Yes |
| `log --run RUN_DIR --outcome ...` | Records how a finished run turned out | No |
| `stats [--tag NAME]` | Summarises the outcome log by seat (outcomes, findings, worker hours, tokens and the Claude CLI's cost estimate) and the review panels that were given an ID | No |
| `limits [--mark V[:MODEL] --minutes N] [--clear V[:MODEL]]` | Shows, sets or clears an out-of-allowance mark for a vendor's models, or for one model | No |

## Sizing a change

`tier` compares one commit, `--base`, with the working tree. Staged, unstaged and untracked work always counts, across the whole repository.

```bash
# A branch: its commits since it left main, plus anything uncommitted
python3 scripts/worker.py tier --cwd REPO --base "$(git -C REPO merge-base main HEAD)"
# Uncommitted work only
python3 scripts/worker.py tier --cwd REPO --base HEAD
```

- Use the merge base, not `main` itself: once `main` has moved on, comparing with it counts other people's changes too. A range such as `main...HEAD` is refused.
- Without `--base` the check uses `HEAD`. If nothing is uncommitted it is `blocked`, because the work may already be committed. An explicit `--base HEAD` on a clean checkout reports an empty change as `small`.
- `base` in the result gives the reference, the commit it stood for and whether you gave it; `scope` says whether commits were counted.
- The minimum is `small`, `medium` or `large`. `medium-wide` and `critical` depend on what the change could break, which a diff does not show, so the orchestrator chooses them.
- The minimum tier comes from the components touched, schema or public-interface changes, security or deploy files, size, and whether tests changed.
- The result shows how many changed lines are in test files. Long new tests alone can make a change large. `tier.test_line_weight` in `roles.json` sets how much a test line counts, and only the user changes it.
- A renamed file counts once, and both its old and new path are checked for risk. If any Git command fails, the check is `blocked`.

## Running a worker

```bash
python3 scripts/worker.py run --role review-openai --cwd /projects/example \
  --brief-file /tmp/review-brief.md --require-file .sd/checkpoint.diff
```

Launch in the background and wait for the command to exit. One command is one worker. Do not poll it, send status prompts or start a duplicate.

- `--role`: the only way to choose a model. There is no model flag; change a seat by editing `roles.json`.
- `--effort`: raise effort within the role's range (`roles` shows it). Lower or out-of-range values are refused. Where `roles.json` maps a model's efforts to separate IDs (the Google seats), the chosen effort selects its own ID; a missing ID is refused, never replaced by another.
- `--brief-file`: a UTF-8 file, or `-` to read the brief from standard input.
- `--require-file`: repeat for each guide or evidence file. Each must be a readable file under `--cwd`; it is checked before launch and named in the brief. Keep these out of any `.cache` folder (see "Google read roles").
- `--web`: allow web search for this assignment. Off by default.
- `--resume-run`: the exact run directory of the earlier call, for the one follow-up.
- `--fallback`: use the role's fallback seat now. `--no-fallback`: never use it for this run.
- `--wait-for-slot SECONDS`: when this orchestrator's pool is full, or the machine is at a limit the owner set, wait up to this long for a free slot instead of being refused. Default 0; at most 7200.
- `--pool NAME`: say which orchestrator the job belongs to. Use one name for the whole session. Needed when calling through `wsl.exe` or from a sandbox, or when `status` shows the launcher cannot tell your session apart; see "The worker pools".
- `--timeout`, `--max-steps`, `--max-tokens`: leave them out for the role's own limits (see "Limits for each role"). Pass one only for a job that is unusually large or small.
- `--task-id`, `--checkpoint`, `--panel-id`, `--tag`, `--review-tier`, `--author-vendor`: optional labels, described next.

### Labels on a run

Labels say what a run was for, so that separate commands can be grouped later. The launcher records them and never acts on them: they do not reach the worker or change its seat. It never groups runs by time; runs belong together only when you give them the same ID.

| Flag | Recorded as | Meaning |
|---|---|---|
| `--task-id` | `task_id` | The user's task |
| `--checkpoint` | `checkpoint` | The frozen state under work, such as a commit ID |
| `--panel-id` | `panel_id` | One round of review: the same value on every seat |
| `--tag` | `tag` | One word that keeps a batch or evaluation apart. `stats` leaves tagged runs out by default, so do not tag ordinary work |
| `--review-tier` | `review_tier` | The tier of the review round: `medium`, `medium-wide`, `large` or `critical` |
| `--author-vendor` | `author_vendor` | Who wrote the work: `anthropic`, `openai` or `google` |

- The first four take 1 to 64 ASCII letters, digits, `.`, `_` or `-`, starting with a letter or digit. Paths, spaces and common credential shapes are refused. That check cannot recognise every secret, so use opaque labels such as `task-7` and never put a path, customer name or other private data in one.
- Each label given is a top-level field of `request.json`, `result.json` and the receipt. One that was not given is absent, as in runs made before labels existed.
- A no-answer retry and every fallback seat carry the same labels. A resumed run inherits them, so leave the flags out. A different value is refused before the follow-up is spent; a label the earlier run lacked may be added. So resume a reviewer only on the same checkpoint. A recheck of changed work is a fresh run with a new `--checkpoint` and `--panel-id`.
- `author_vendor` is not the vendor that ran. The receipt's `vendor` is the one that actually ran, and `fallback_for.vendor` is the one requested when a fallback stood in.

For a panel, give `panel` the IDs once and pass its `run_flags` to each seat's `run`:

```bash
python3 scripts/worker.py panel --tier large --author-vendor openai \
  --task-id task-7 --checkpoint a1b2c3d --panel-id task-7.review-1
# "run_flags": "--task-id task-7 --checkpoint a1b2c3d --panel-id task-7.review-1 --review-tier large --author-vendor openai"
```

`run_flags` holds a `--tag` only if you gave one, and no `--review-tier` for a small change, which has no seats. State the author: `panel` assumes `anthropic` when you do not, and `run_flags` would record that. Use a new `--panel-id` for each new round, such as `task-7.review-2` after a rework, with its new checkpoint. One panel can hold several run directories for a seat (a retry, a fallback, a resume), so count seats by role, not by run.

### Limits for each role

A run's time, step and token limits come from three places, the later winning: `defaults` in `roles.json`, the role's own `limits` there, and a flag on the command line. `worker.py roles` prints the result for every role. A fallback seat keeps the role's limits. With neither entry in `roles.json` the built-in limits are 900 seconds, 60 steps and 600,000 tokens.

| Roles | Seconds | Steps | Tokens |
|---|---|---|---|
| `write`, `write-hard`, `write-realism`, `build-new` | 3,600 | 250 | 1,000,000 |
| `review-google` | 1,800 | 150 | 2,000,000 |
| `review-google-light`, `advise-google`, `advise-carbon`, `advise-hydrogen`, `advise-helium` | 1,800 | 150 | 1,000,000 |
| The other review and advice roles | 1,800 | 150 | 600,000 |
| `map`, `plan-ground`, `diagnose-wide` | 900 | 120 | 1,000,000 |
| Everything else | 900 | 120 | 600,000 |

The token ceiling counts tokens that were not cache reads, because that is the one count the three vendors report alike: Codex counts cache reads inside its input, and Claude and Antigravity report them apart. The receipt gives both `reported_total_tokens` (as the vendor reports it) and `reported_uncached_tokens`. A run that passes the ceiling keeps its status and gains `over_token_ceiling`.

All paths are Linux paths. Convert Windows paths with `wslpath`.

### Why effort and seats are rationed

Check available allowances before launching a panel. Reserve Fable for difficult tasks and use Sol and Luna for volume. Medium reviews pair Haiku with Sol, or with Helium when OpenAI wrote the change. Medium-wide reviews use all three light seats. Large reviews pair Haiku and Sol with Neon. Critical reviews use all three full seats.

## Advice roles

An advice worker gives its own recommendation on one question, with the options it weighed and what it could not check.

- Give it the question, the constraints and the files to read. Add `--web` when the question needs current facts. Check what it claims about the code before you rely on it.
- Use a role named after a model only when the user asks for that model. Their request settles the choice, so allowance guidance does not argue against it.
- A model with no role of its own is the seat of its vendor's role, as `worker.py roles` shows. A model in neither place needs an entry in `roles.json`, which the user adds.
- No advice role has a fallback seat, because one model's view does not answer a request for another's.
- Do not bend `map` or `plan-ground` to this purpose.

## What each vendor's launch does

| | Anthropic (`claude -p`) | OpenAI (`codex exec`) | Google (`agy -p`) |
|---|---|---|---|
| Read-only enforced by | Tool list: Read, Glob, Grep only; mode `dontAsk` | Codex sandbox `read-only`, approvals `never` | A throwaway copy compared before and after; mode pinned to `plan`; `--sandbox` |
| Model ID | `--model` from `roles.json` | `-m` from `roles.json` | The effort-qualified ID that `roles.json` lists for the run's effort (for example `gemini-4-neon-high`), plus `--effort`; refused if absent from `agy models` |
| Shell for the worker | None in read roles | Read-only shell except for `write-realism` | Antigravity's sandboxed terminal |
| Can run `git diff` | No | Yes | No (the copy has no `.git`) |
| Sub-agents | Agent tool absent from the tool list | Disabled through Codex feature flags | No switch is documented; contract forbids it |
| Step limit | `--max-turns` | Counted from the event stream | None; time limit only |
| Time limit | Launcher stops the process group | Launcher stops the process group | `--print-timeout`, then the launcher 15 seconds later |
| Resume | `--resume SESSION` | `exec resume SESSION` | Not supported here; use a fresh handoff |
| Billing and secret guard | Known provider keys, login overrides and routing variables of every vendor, and other services' tokens, keys and passwords, removed from the child | Same, and only a ChatGPT-plan login is accepted | Same |
| User customizations | Off: `--safe-mode`, no settings files, no auto memory; see below | `--ignore-user-config` | Not switched off |
| Instruction file it loads | None; pass `CLAUDE.md` with `--require-file` | `AGENTS.md` | Antigravity's own rules files |

Because two of the three vendors cannot run `git diff`, always write the checkpoint diff to a file under `--cwd`. You MUST pass that file with `--require-file` to every reviewer.

### What a Claude worker starts without

Every Claude run, resumed ones included, gets `--safe-mode`, an empty `--setting-sources` and `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`.

- **Off:** plugins, hooks, `CLAUDE.md`, auto memory and the user, project and local settings files. Permission rules in those files, denials included, do not apply either. Put a restriction that matters in the brief or the project rules.
- **Still on:** managed policy, the subscription login, and the role's own model, effort, tools and denied commands.
- A Claude Code whose `--help` does not list `--safe-mode` is `blocked`. It is never started without the flag.
- A resumed session keeps the context it already had. If an older launcher started it, that can include `CLAUDE.md` or memory text. Start a fresh worker when that matters.

### Variables removed from every worker

These apply to all three vendors. The lists are in `worker.py`. `result.json` and `doctor` give the names removed, never values.

- **Model providers:** keys, login overrides and routing variables, by known name (`PROVIDER_ENV_PREFIXES`, `PROVIDER_ENV`). This includes `GOOGLE_APPLICATION_CREDENTIALS`.
- **Any other service:** every variable ending in `_TOKEN`, `_API_KEY`, `_ACCESS_KEY`, `_SECRET_KEY`, `_PRIVATE_KEY`, `_PASSWORD` or `_SECRET`, or named just that without the underscore, in either case (`SECRET_ENV_SUFFIXES`). A command that needs one, such as a private package install or a cloud test, fails in a worker; run it yourself.
- **Claude only:** `CLAUDE_CODE_OAUTH_TOKEN` and `CLAUDE_CODE_OAUTH_REFRESH_TOKEN`, its subscription login, reach Claude workers and no others.
- **Left alone:** `AWS_ACCESS_KEY_ID` (an identifier, useless without its secret), `GOOGLE_CLOUD_PROJECT`, proxies, the CLIs' config folders, and preferences such as `MAX_THINKING_TOKENS`.

This matches names and is not a secret scanner. A secret under another name, inside a URL or in a file is still within a worker's reach.

### What Claude reports about its run

- A run that ends at `--max-turns` is `step_limit`, not `failed`. It cannot be resumed and never counts as exhausted allowance. A timeout or cancel by the launcher ranks first.
- `served_model`, in the receipt and `result.json`, is the model Claude's `modelUsage` names. It is null when that names none or several, and always for Codex and Antigravity. `model` stays the one requested.

### Write roles

- `write-realism` uses GPT-6.3 Astra for implementation of realistic visualizations with Codex `workspace-write`, approvals `never`, high effort by default and optional `xhigh`. Run it in the intended project with a scoped brief. File assignments are instructions, while write permission covers the workspace. The launcher checks the role and model. The orchestrator judges whether realism is requested. No automatic fallback is configured. All other OpenAI roles retain read-only access.
- Example: `python3 scripts/worker.py run --role write-realism --cwd /path/to/project --brief-file /path/to/brief.md`

- `write` and `write-hard` run `claude -p` with Read, Glob, Grep, Edit, Write and Bash in the directory you name, in `acceptEdits` mode. `git commit` and `git push` are denied, and the contract tells the writer to leave its changes uncommitted. A writer that tries anyway is refused; the receipt counts it under `refused_commit_attempts` and the status is unaffected. Any other refused action still gives `needs_attention`. The receipt lists `changed_paths`; see "What a writer changed".
- When two writers could overlap, create a worktree yourself (`git worktree add`) and pass its path as `--cwd`.
- `build-new` runs only in a folder made by the `scratch` command. It is refused anywhere else.
- A scratch copy can be used again, so its links are checked before every `build-new` writer, including a fallback seat and a follow-up. The run is `blocked`, with no attempt used, if any link is absolute (even one back into the copy) or leads outside at any step. Folders the comparison skips, such as `.git` and `node_modules`, are checked too. So is a copy that cannot be checked in full: an unreadable folder, or more than 500,000 files and folders or 300 seconds. A Python virtual environment usually holds an absolute link to its interpreter, so remove it before the next run. This is a check at the start, not isolation: it does not see hard links, and it does not stop a worker from making a link and writing through it during its run.

#### What a writer changed

For every write and scratch-write run the launcher records each file's type, permissions, link target and a digest of its content before the worker starts, and compares afterward. Work that was already uncommitted is not reported unless the worker altered it. Edits the worker committed, reverted or gave their old size and time are reported, and so are deletions. An edit the worker undid itself is not.

- **In a Git repository** (`write` roles): tracked files plus untracked, non-ignored ones under `--cwd`, including nested repositories and submodules. Ignored files, such as build output, are left out. The ignore rules in force at each look apply, and a file seen at the start is always compared again. If `.gitignore` is in the list, check for files it newly hides.
- **Elsewhere, in an ignored folder, and in every scratch copy**: all files except those in folders named `.git`, `node_modules`, `.venv`, `venv`, `__pycache__`, `.tox`, `dist` or `build`. A builder's output in one of those is not listed.
- Links are compared, never followed. Pipes and devices are noted, never opened (Git does not list them). Empty folders are not reported. The launcher's own records are left out when they sit under `--cwd`.
- `result.json` holds the full `changed_paths`. The receipt shows the first 50, with `changed_paths_count` and `changed_paths_truncated`. Records hold paths only, never content, digests or link targets.
- If the starting state cannot be read in full, the run is `blocked` before any call and no attempt is used. If the comparison afterward cannot be finished, the receipt has `changed_paths_incomplete`, and a run that would have been `reported_complete` is `needs_attention`. Each look is bounded at 500,000 paths and about 300 seconds, nested repositories included. Outside Git, folders count as well as files. Both bounds apply while the files are being listed, so a huge folder is not first read into memory, and a Git that is still listing at a bound is stopped.

### Google read roles

Antigravity's `--mode` accepts `accept-edits`, `auto` and `plan`. Read roles pin `plan`, the least-privileged of these; `build-new` pins `auto` inside its scratch copy. `plan` is not treated as a guarantee: left unset, headless runs use a mode that edits files, and a denied tool call still exits with success. So:

1. The launcher copies `--cwd` (tracked files plus untracked, non-ignored ones, so uncommitted work is included) to a private folder and runs the worker there.
2. Afterward it compares the copy with what it started as. Any change gives `scope_violation` and the copy is kept for inspection. Your repository is never touched. If the run ends in an error, the copy is removed unless the worker had changed it.
3. A denial notice on stderr gives `needs_attention` when the worker still reported, and `no_answer` when it did not.

A headless Antigravity run cannot ask for approval, and one refused tool call ends it with an empty answer. Three things keep that rare and cheap:

- **The contract.** Every Google read worker is told to use only its file and search tools, inside the working directory, and not to open a `.cache` folder.
- **Required files under `.cache`.** Antigravity 1.5.27 refuses to read anything under a folder named `.cache`, whatever the settings (other hidden folders and git-ignored files are read). A `--require-file` under one is also copied to `sd-required/` in the worker's copy, and the brief names that path. The receipt lists the copies under `required_files_copied`. The folder names are in `google_unreadable_dirs` in `roles.json`.
- **A second try, then the fallback seat.** A run that ends empty after a refusal is `no_answer`. The launcher runs the assignment once more on the same seat, with a line saying which permission was refused; the second receipt carries `retry_of`. If that is empty too and the role has a fallback seat, the assignment runs there. `limits.no_answer_retries` (0 to 2, default 1) and `limits.fallback_on_no_answer` (default true) in `roles.json` change this. No model is marked as limited.

The copy catches edits inside the working directory. It does not contain side effects elsewhere, such as writes to the home folder or network calls; Antigravity's own terminal sandbox is the only guard there. For a repository where that matters, run the launcher inside a container or a separate user account.

Copies, for these roles and for `scratch`, follow Git's ignore rules wherever the folder sits in a repository or linked worktree: rules from the folders above it, from nested `.gitignore` files and from `.git/info/exclude` all count, and tracked files are copied even when a rule matches them. The run is `blocked` and nothing is copied when those rules cannot be applied: Git is missing or fails, the nearest `.git` is damaged, an ignore file cannot be read, or the folder is itself ignored and holds no tracked files. To give a Google reader an ignored file, name it with `--require-file`. A folder with no `.git` in it or above it is copied without asking Git (an empty `.git` folder above it does not count, unless there is another `.git` above it that is not empty), except for the generated and dependency folders listed under "What a writer changed"; the ignore rules of repositories nested inside such a folder are not applied, so point at the repository itself.

Copies, for these roles and for `scratch`, are capped by `--max-copy-mb` (default 500, required files included). For a large repository, point `--cwd` at the relevant subdirectory.

A link is copied as a link when it stays inside the folder. One that is absolute, or leads outside at any step, stops the copy, and so does a tracked file reached through such a link. This includes an absolute link back into the same repository, because in a copy it would point at the original. Remove the link, have Git ignore it, or narrow `--cwd`. A copy that fails for any reason, including a file that cannot be read, is removed whole.

Antigravity takes the prompt as one command-line argument, which Linux caps at 131,071 bytes. A longer assembled prompt (contract, project rules and brief) is `blocked` before the job queues. Put long material in files and name them with `--require-file`. This applies to `build-new` too.

## Statuses

| Status | Meaning | What to do |
|---|---|---|
| `reported_complete` | The worker finished and wrote a report | Verify the findings yourself |
| `needs_attention` | Finished and reported, but a tool action was denied or the list of changed files is incomplete (`changed_paths_incomplete`) | Treat the report as possibly partial; in the second case inspect the folder yourself |
| `no_answer` | The vendor's CLI ended the run with an empty answer after a refused tool call, and so did the second try (a writing role gets no second try) | No report came back and no attempt is used. For a writing role, inspect the folder first: the worker had begun. If the role has a fallback seat you will not normally see this status: the fallback's receipt arrives instead, with `fallback_for` |
| `scope_violation` | A read-only Google worker changed its copy. Your repository is untouched | Discard the report, tell the user, inspect `kept_snapshot`. Not resumable |
| `failed` | The CLI or the turn reported failure, including a writer whose allowance ran out after it may have begun | See `error`. After a writer, inspect the folder first; a valid session may be resumed within its allowance |
| `timeout` / `step_limit` | The launcher stopped the worker at its own limit, Claude ended the run itself at `--max-turns` (`step_limit`), or Antigravity's own time limit fired (its partial response is kept in `summary.md`) | Not resumable; a fresh handoff uses the remaining attempt |
| `cancelled` | The launcher itself was stopped from outside, for example when the orchestrator's session ended | Continue it once with `--resume-run` without using the follow-up. Google runs, and runs with no session ID, are rerun fresh instead under the same once-only allowance. Log the cancelled run as `unused` |
| `protocol_error` | No session or no final message | Inspect local diagnostics; not resumable |
| `limit_reached` | The vendor reported that its allowance is exhausted. A writer gets this status only with proof that it did no work; a reader may have begun | A first call uses no attempt. A resumed run uses its follow-up unless the receipt has `followup_released`. If the role has a fallback seat you will not normally see this status: the fallback's receipt arrives instead, with `fallback_for` |
| `blocked` | Bad input, missing CLI, login, a disabled role, a rule in `roles.json`, a Google model ID absent from `agy models`, a Google prompt that is too long, an unsafe link in a copy or in a reused scratch copy, a writer's folder that cannot be read in full, or another writer in an overlapping folder | No model call was made and no attempt is used. One exception, which the message states: the guardian died without saying whether the worker started |

A receipt with `over_token_ceiling` means the run used more tokens than the role's ceiling. Its status is unchanged and may be `reported_complete`. Always record it in the ledger.

The receipt's `model` is the model requested. Codex does not report the model it served, so do not describe it as verified.

## Records

The run directory is the `sd-workers` folder in `$HOME/.cache` (override with `SD_WORKERS_HOME`):

- `runs/<id>/`: `brief.txt`, `request.json`, `stdout.log`, `stderr.log`, `summary.md`, `result.json`
- `snapshots/`: kept only when a read-only Google worker changed its copy
- `scratch/`: scratch copies for `build-new`; delete them when the work is integrated
- `calibration.jsonl`: the outcome log; see "The outcome log" below
- `pools/<id>/`: one folder per orchestrator, holding its `worker-N.lock` slots, a `pool.json` note of how it was identified, and a `waiting-<pid>.json` file for each queued job
- `writers/`: the directories that running writers have claimed
- `resume-<session>.claim`, `continue-<session>.claim`: a session's used or reserved follow-up, or its free continuation
- `machine-N.lock`: present only when a machine-wide ceiling is set
- `limit-<vendor>-<model>.json`: an active out-of-allowance mark

The project rules file is kept apart, at `~/.config/sd-workers/project-rules.json` (override with `SD_PROJECT_RULES`), so installing a new copy of the skill or clearing the cache does not remove it.

Run records can contain source code and task details. Do not paste the logs into the conversation unless they are needed.

### Recording an outcome

```bash
python3 scripts/worker.py log --run RUN_DIR --outcome accepted --note "why"
```

| Outcome | Use it when |
|---|---|
| `accepted` | The work was used as delivered |
| `accepted-after-followup` | It was sound as first written and finished by its own one follow-up, such as test gaps closed |
| `reworked` | You or another worker had to correct it. `--rework-cause` may name why, with the choices in `log --help` |
| `rejected` | It was not used because of a fault in the work |
| `unused` | It did no work or was not needed, such as a cancelled or `no_answer` run, or your brief was at fault. Say which in the note |

- Always give a note.
- For reviewers add `--confirmed`, `--false` and `--unique` counts. A finding is confirmed only by a failing test or the user, named with `--confirmed-by test` or `--confirmed-by user`.
- If you learn more later, log the run again. Its last entry is the one that counts.
- Never spend a model call to produce these numbers.

### The outcome log

`log` adds one line to `calibration.jsonl` under a lock and never changes an earlier line. Besides the outcome, counts and note, a line holds:

- the role, vendor and effort that ran, and `model`, the model requested
- `served_model`, `task_id`, `checkpoint`, `panel_id`, `tag`, `review_tier` and `author_vendor`, when the run's `result.json` has them. A value that is not a one-line name is left out and listed under `ignored_run_fields`; a bad `tag` stops the entry
- `cwd`, and `project_id`, a digest of the repository's path. Two worktrees are two projects
- `fallback_for`, the seat this one stood in for. The reasons stay in the run's own record, because they quote the vendor
- `cost_usd` as the CLI reported it, and `run_cost_usd`, this run's share. Claude's figure covers the whole session, so a resumed run's share is the rise above the earlier run's figure, or null when that figure cannot be read
- `rework_cause`, if given

Counts cannot be negative, `--unique` cannot exceed `--confirmed`, and `--confirmed` needs `--confirmed-by test` or `user`.

`stats` reads the log like this:

- **One run, one entry.** Entries are matched by resolved run directory and the last valid one counts. `records` gives the superseded, malformed and invalid rows, the last with reasons. An invalid row is skipped and does not replace a valid one.
- **Tags apart.** Only untagged runs count by default; `--tag NAME` counts only that tag. `runs_by_tag` lists the tags there are.
- **Versions apart.** Runs with different `served_model` values are different seats, each needing its own twenty runs. With no version reported, or only an alias such as `opus`, the seat's `model_version` says it is not verified. Do not name a version for that seat.
- **Unknown is not zero.** `uncached_tokens` adds up `reported_uncached_tokens` only. A `runs_without_…` count says how many runs lacked a figure, and a total is null when every run did.
- **Older rows still count.** Confirmed findings with no source are shown as `confirmed_without_source`, not as confirmed. If an older run's record is gone, its cost is added as reported and counted under `runs_with_possibly_cumulative_cost`.
- **Panels.** Logged runs of review roles are grouped only when `panel_id`, `checkpoint`, `task_id`, project and `author_vendor` all match; `missing_identifiers` names any that were absent. A vendor is usable with a `reported_complete` run and partial with `needs_attention`. Other statuses, and outcomes `rejected` and `unused`, do not count. A fallback counts for the vendor that ran. A resumed review is not a repeat.
- **Seats of a panel.** `expected_seats` are the ones `panel` names for the round's `review_tier` and author. The seats changed on December 31, 2026. A round that ran a seat only the earlier plan had, and none that only today's has, is judged by the earlier plan. Any other round is judged by today's. `filled_seats` have a usable review from any vendor; `missing_seats` have none, or only a partial one. `filled_by_another_vendor` names filled seats whose own vendor gave no usable review, so do not report that round as full vendor coverage. `complete` is true only when no seat is missing or filled by another vendor. All of these are null when an identifier is missing, the runs disagree on tier or author, or a run has no tier; `unknown_because` says which. They are never worked out from the number of runs.

`stats` prints no working directory, note or raw log, and an identifier that is an absolute path is shown as a digest.

## Fallback seats

A role in `roles.json` may list `fallback` seats, tried in order. Each names a vendor, a model and an effort. A role without one reports `limit_reached`.

| Role | Falls back to | Why |
|---|---|---|
| `map`, `plan-ground` | Opus, medium | Next-best repository Q&A after Neon |
| `diagnose-wide` | Opus, high | Top debugging score among the rest |
| `review-google-light` | Opus, high | Haiku and Sol are already seated. Keeps Fable's share for large work |
| `review-google` | Fable, high, then Opus, high | Fable differs from every other seat on large and critical reviews |
| `build-new` | Fable, high, then Opus, high | General visual polish |
| `write-hard` | Fable, high | When Opus reaches its limit |
| `plan-open` | Opus, high | When Fable reaches its limit |
| `tiebreak` | Astra, extra-high | A different vendor from the usual author |

1. A run that fails with the CLI's own out-of-allowance message becomes `limit_reached`. The message is looked for only in the final error of the CLI's structured output, never in stderr or the worker's report. For a role that writes, the CLI's own record must also show that no work was done, as "Proof that no work was done" describes; without that the run is an ordinary `failed`, with no mark and no second writer.
2. That model is marked as limited in `limit-<vendor>-<model>.json`. When the message names its reset, the mark lasts until then plus a minute, and never more than a week. Two forms are read: a duration ("Resets in 133h21m28s", Antigravity) and a clock time with a zone ("resets 3am (America/New_York)", Claude Code). Otherwise it lasts `limits.cooldown_minutes` (60 by default). Marks are per model: Fable reaching its weekly share leaves Opus unmarked.
3. The same brief, files and limits then run on the next seat in the same command. The receipt names the seat that did the work and adds `fallback_for` with the reasons and the limited run's directory.
4. While a mark is active, runs skip that seat without calling it. If every seat in a chain is marked, the role's own seat is tried anyway.
5. After a mark expires, the next run tries the seat again. If it is still limited, that costs one fast, empty call and the mark is renewed.

Rules the launcher enforces on fallback seats:

- A fallback keeps the role's access and lens.
- A fallback for a writing role must be an Anthropic model. For `build-new` it writes in the same scratch copy.
- A chain cannot repeat a model, and cannot name a Sonnet model.

A follow-up to a fallback run continues the fallback seat. `--effort` applies to the role's own seat only.

A reading run that ended with `no_answer` twice also moves to the next seat, as "Google read roles" describes. That is the only other case.

The recognised messages are in `DEFAULT_LIMIT_PATTERNS` in `worker.py`. Each is a specific wording that must open the error, such as "You've hit your … limit", "Individual quota reached" or "RESOURCE_EXHAUSTED: quota exceeded". A bare "quota" or 429 does not count, and neither does a CLI giving up after HTTP 429 ("exceeded retry limit, last status: 429 Too Many Requests", "request rejected (429)"): that can be a passing slowdown, so the run is an ordinary `failed`, with no mark and no fallback. A message about this machine or the run itself (disk quota, disk space, open files, a step, turn, context or tool limit) is never an allowance message, whichever pattern it matches. To match a message they miss, add a `patterns` list of regular expressions under `limits` in `roles.json`; it replaces the defaults, searches the same error and keeps those exclusions. To switch by hand, use `limits --mark google` for every model of a vendor or `limits --mark anthropic:fable` for one. `--minutes N` sets how long, and `--clear` removes the mark.

### Proof that no work was done

`result.json` records `no_work_verified`. It is true only when the run failed, the comparison of the writer's folder was complete, no changed path was seen, and the CLI's own output shows an unused run:

- **Claude Code:** a failed result, not one of its own turn limits, that reports zero tokens, no new cost, no denied tool and at most one turn. The CLI's cost figure covers the whole session, so on a first call any cost counts as work, and on a resumed run only a rise above the earlier run's `reported_cost_usd` does. If the earlier run recorded no cost, as a cancelled one does not, the other counts decide.
- **Codex:** the turn failed, and the event stream holds no item of any kind and no event the launcher does not know.
- **Antigravity:** status `ERROR` with zero turns, zero tokens, no response and no denied tool.

Missing counts are not proof, and neither is an empty list of changed paths. A writer is started again, on the same seat or the next, only with this proof. A `no_answer` run never has it, because a refused tool call means the model had begun.

## One follow-up

Pass the earlier run's exact directory to `--resume-run`. The launcher checks that the working directory, role, model, effort and web setting are unchanged and reserves the single follow-up for that session, including against concurrent reuse. The receipt's `attempt` is 1 for a first call and 2 for its follow-up.

The reservation is given back in two cases only:

- **The worker never started.** Another writer held the folder, its starting state could not be read, preparing the run failed, or the operating system could not start the CLI.
- **An unused denial.** The resumed run ended in `limit_reached` with `no_work_verified`. The receipt's `followup_released` names the original run: resume that one again once the allowance returns. The denied run's own directory cannot be resumed.

Anything less certain, such as a crash or a kill once the start was under way, or a guardian that died without saying whether the CLI started, uses the follow-up. The same rules cover the free continuation of a cancelled run.

Runs that ended in `timeout`, `step_limit`, `protocol_error` or `scope_violation` are not resumable, and neither are Google runs.

### Continuing a cancelled run

A `cancelled` run was stopped from outside, not by its own limits, so resuming it is a continuation and not a follow-up:

- The continuation keeps the same `attempt` number and the receipt adds `continued_cancelled_run`.
- It is allowed once per chain of runs. If the continuation is cancelled too, resuming again uses the follow-up.
- A cancelled run can be continued by only one command.
- The normal follow-up is still available afterward.

The launcher records `cancelled` when it receives a terminate or hang-up signal, stops the worker and writes its result. A signal that arrives after the worker exited, or after the launcher began stopping it for its time or step limit, does not make the run `cancelled`: it keeps the status it had earned. If the launcher is killed outright, no result is written and there is nothing to resume.

Claude workers are started with a session ID chosen by the launcher, because Claude reports its ID only when a run ends. Codex reports its ID as soon as the run starts. Either way a run cancelled part-way has an ID to continue from.

## The worker pools

Each orchestrator has its own pool of workers, shared by every vendor. Another session on the same machine has a pool of its own, so two projects delegating at once do not wait on each other unless a machine-wide limit is set and reached. A job that finds its pool full, or the machine at one of those limits, is refused with `blocked` unless it was started with `--wait-for-slot`, in which case it checks once a second until a slot frees or its wait runs out.

The launcher works out which orchestrator a job belongs to, in this order:

1. A name given with `--pool NAME`, or in the `SD_POOL` environment variable.
2. The session ID the harness puts in the commands it runs. Claude Code sets `CLAUDE_CODE_SESSION_ID`, and a resumed session keeps its ID, so it keeps its pool. After that, `CODEX_THREAD_ID` and then `CODEX_SESSION_ID` are used where they are exported.
3. The nearest process above the launcher that is not a shell or a wrapper such as `timeout`. In practice that is the harness process.
4. If none of those works, one pool shared by every job that could not be told apart. This includes a command started through `wsl.exe` with no name or ID: only WSL's own processes (`Relay(N)`, `SessionLeader`, `init`) are above it, and they are new for each command.

**From Windows, or from a sandbox, pass `--pool` yourself.** Windows does not forward its environment variables to Ubuntu, so a `CODEX_THREAD_ID` or `CLAUDE_CODE_SESSION_ID` set there does not reach the launcher. A sandbox may hide the harness process or start a new wrapper for each command. Choose one name when the session starts and pass the same one on every `run` and `status`:

```powershell
wsl.exe --exec python3 /path/to/worker.py run --pool "example-session" --role ROLE --cwd DIR --brief-file FILE
```

One session is one name. A new name for each job would get around the owner's limit. Without a name the job still runs, but shares its slots with every other session that could not be told apart.

`worker.py status` prints the pool this command lands in and how it was identified (`identified_by`), the jobs running and waiting in it, and the same for every other pool with live jobs. Run it twice in a new harness: if the two runs do not report the same pool ID, or report the shared pool, pass `--pool` with one name for the session on every `run`.

Three settings in `roles.json` under `limits` belong to the owner:

- `workers_per_orchestrator`: how many workers one orchestrator may run at once, from 1 to 12.
- `min_available_memory_mb`: a floor on the machine's available memory (`MemAvailable` in `/proc/meminfo`). A job that finds less than this is treated like one that finds its pool full: refused, or queued with `--wait-for-slot`. It counts everything on the machine, not only workers. Leave it out for no memory check.
- `workers_on_machine`: a ceiling on workers across every orchestrator, no smaller than the first number. A job needs a free slot in its own pool and one under the ceiling. Leave it out for no ceiling.

`worker.py status` prints all three as they stand, with the memory available now. An edit takes effect on the next `run`. Workers already running keep their slots.

The memory floor is a check at the start, not a guarantee. Jobs that start in the same second all see the same figure, and a worker grows after it starts, so set the floor with room for a full pool of new workers. If the figure cannot be read, the job starts.

Each run's `result.json` has a `memory` record, and the receipt carries its `peak_memory_mb`. The peak is the resident memory of the worker and everything it started, summed and read every two seconds; it reads high because a page shared by several processes is counted once for each, and it misses a spike between two readings. The record also holds the machine's available memory when the worker started and the lowest seen while it ran. `worker.py memory` summarises these across runs, by vendor and access.

A queued job has not started: its follow-up is not claimed and its own `--timeout` has not begun. Every other check (the brief, required files, the role, the CLI's readiness, the model) runs before it queues, so a job that could never run is refused at once. The receipt's `waited_for_slot_seconds` separates queueing time from `elapsed_seconds`. Queued jobs start in no particular order. A queued job that is stopped, or whose wait runs out, returns `blocked` and uses no attempt.

## Project rules

The owner may write rules for a project in `~/.config/sd-workers/project-rules.json`. With no file there are no rules. A file that cannot be read, or is malformed, blocks every run until it is fixed, so a typing slip never switches the rules off. [project-rules.example.json](project-rules.example.json) is a starting point.

```json
{"projects": [{
  "name": "example",
  "under": ["/projects/example", "/tmp/example-copies"],
  "no_workers_in": ["/projects/example/live"],
  "refuse_if_present": ["records"],
  "contract": ["Cap every test run's memory.", "Use example.com addresses in tests."]
}]}
```

- `under`: one path or a list. The entry applies when `--cwd` is one of them or inside one. If several entries apply, the one with the longest path wins.
- `no_workers_in`: folders where no worker runs, whatever the role. The run is blocked before any call.
- `refuse_if_present`: paths relative to `--cwd`. If one exists there, the run is blocked, because a Codex or Claude worker could read it and a Google worker's copy would include it.
- `contract`: lines added to every worker's standing contract for this project.

A blocked run names the rule. The receipt and `request.json` carry `project_rules` with the entry's name. Only the owner edits this file.

To run a batch, start every job as its own background command with the option set. Do not wrap the launcher in a queue script. The older `smart-delegate-codex` skill keeps its own separate pool; do not run both skills on the same task.

## Astra 6.3 on Ubuntu

Use a Codex CLI that supports the configured models. For compatibility with system Codex CLI 0.174.0 at `/usr/bin/codex`, you may set `SD_ASTRA_CODEX` to the absolute path of a trusted alternative executable. Only Astra uses this override. Without a usable override the launcher keeps the default CLI. Check `openai.astra_cli` in the doctor report before dispatch. Keep run records and CLI paths private.

## Incident tracing on Ubuntu and WSL

Use the Ubuntu filesystem. The default is `traces/<run-id>/` inside the run directory (or
`$SD_WORKERS_HOME/traces/<run-id>/`). Each `run` attempt and `tier` invocation has a fresh ID.
The first record precedes preflight, waiting, snapshot creation and CLI startup. If the launch
gets that far, the ID matches `runs/<run-id>/`. A blocked attempt or tier check can have a trace
without a run folder. Fallbacks can have the same launcher PID across separate IDs.

- `launch.jsonl` contains the launcher and, on spawn, the direct worker. Each process has PID,
  parent PID, session, start time in kernel clock ticks since boot and RSS in KiB. Divide
  `start_ticks` by `ticks_per_second` for start seconds since boot. Each event includes UTC,
  Linux boot ID and boot-relative sample time. The command is a fixed launcher label or an
  allowlisted process name. Arguments, arbitrary names, prompts, environment and paths are omitted.
- `samples.jsonl` starts at worker spawn, with a separate timer every two seconds from launcher
  startup. It includes the launcher, visible descendants including nested sessions, and the
  worker session. Summed RSS includes shared pages more than once. It is neither anonymous RSS
  nor the total WSL footprint. The existing vendor-only peak in result.json excludes the launcher.
  A sample lists up to 512 processes and reports how many were omitted from the detail.
- Writes flush and fsync each record. After a crash ignore an incomplete final line. The last
  sample predates the failure and can miss a spike, a short-lived child or a detached process.
  If tracing cannot start or continue, stderr warns and ordinary work can continue. Use a private
  Linux cache rather than a shared mount. Directories use 0700, files 0600. Each sample segment
  rotates after reaching 1 MiB, retaining one previous segment plus the launch file. At launch
  traces older than seven days or beyond 64 recent entries are pruned, skipping locked active runs.
  Existing run artifacts, including raw logs and briefs, have separate retention and may be sensitive.

### Correlate a kernel OOM

In Ubuntu identify the right boot with `journalctl --list-boots` if available. Use
`journalctl -k -b BOOT_ID --utc -o short-iso-precise` for a recorded boot, or `dmesg`
for the current kernel ring when permitted. Look for the actual killed PID and time, not just
the process that invoked the OOM killer. Convert local timestamps using the incident date and
time zone. For the current boot use `cat /proc/sys/kernel/random/boot_id`. A different boot
cannot establish a match. WSL and host clocks may differ, particularly across sleep or recovery.

Run this read-only lookup in Ubuntu, replacing 12345 with the PID. It prints only identity and
memory fields from matching trace rows. Check the UTC window, boot and start ticks to rule out
PID reuse. Follow PPIDs in the same sample to the launcher and check the spawn record.

```bash
python3 - 12345 <<'PY'
import json, os, pathlib, sys
root = pathlib.Path(os.environ.get("SD_WORKERS_HOME") or str(pathlib.Path.home() / ".cache" / "sd-workers")).expanduser()
for path in sorted((root / "traces").glob("*/*.jsonl")):
    with path.open("rb") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except (ValueError, UnicodeError):
                continue
            for row in event.get("processes", [event.get("process", {})]):
                if row.get("pid") == int(sys.argv[1]):
                    print(event["utc"], event["boot_id"], event["run"], event["event"],
                          row, "tree KiB", event.get("tree_rss_kib"))
PY
```

A match links a process to a launcher or worker tree. It does not establish which workload
caused memory pressure. An absent match cannot exclude an unsampled or expired process.
For offline validation use `python3 -B scripts/test_worker.py` from this skill directory.

### Memory limits on parsing

The tier check streams regular untracked files and skips symlinks. Briefs are capped at 4 MiB.
Raw CLI output remains on disk. Codex events over 2 MiB are drained without parsing and flagged,
so step and usage accounting may be incomplete. Oversized non-streaming reports and Codex summaries
over 4 MiB are flagged. Only the last 4 MiB of stderr are inspected and longer stderr is flagged.
These are parsing bounds, not a limit on CLI or descendant memory. The available-memory floor
checks admission only and the six-worker default is per orchestrator.

## How a worker ends, and one writer to a directory

Every worker, in every role, is started by `scripts/guardian.py`, a small private process in a
session of its own. It stops what is left of the worker's session with a terminate signal, then a
kill signal three seconds later, in each of these cases:

- The launcher asks: a time or step limit, or a cancel. Only the first terminate, interrupt or
  hang-up signal cancels the run. Later ones do nothing, so the cleanup and `result.json` complete.
  A first signal that arrives after the worker's main process exited, even while what it left behind
  is being stopped, does not discard its result. One that arrives while a time or step limit is being
  carried out leaves the status `timeout` or `step_limit`.
- The launcher dies, even by `kill -9`. No result is written.
- The worker's main process exits and leaves others running, such as a development server. They are
  stopped before the receipt is printed.

A run with `write` or `scratch-write` access claims its `--cwd` once it holds a slot. Another writer
in the same directory, one above it or one inside it is refused with `blocked`, whichever pool or
vendor it uses and by whatever symlink it got there. It uses no attempt, and `--wait-for-slot` does
not wait for the directory. Readers, and writers in separate directories, run side by side.

Claims are locked files in `writers/` under the run directory. The guardian holds the claim and the
worker slots until the last process has ended, so after a `kill -9` they stay taken for a few seconds
and then free themselves. There is nothing to clear by hand.

Limits:

- A process that starts a session of its own (`setsid`) is not tracked. A CLI that runs its tool
  commands that way has the three seconds to stop them itself.
- If the guardian alone is killed, the launcher stops the worker's main process group. If both are
  killed at once, nothing does.
- Claims cover launchers that share one `SD_WORKERS_HOME`. They do not cover your own edits, or a
  writer that changes files outside its `--cwd`.
