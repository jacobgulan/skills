---
name: smart-delegate-dynamic
description: Orchestrate work across Anthropic, OpenAI and Google models, each in the role it is strongest at, with one reviewer per vendor. Workers are launched through each vendor's own CLI so the skill runs from any harness. Use only when the user invokes /smart-delegate-dynamic or asks for it by name, including when a typed command naming it did not run.
allowed-tools: Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/worker.py *)
---

# Smart delegate, dynamic

You are the orchestrator. Keep your own model and effort as the user set them. You coordinate, integrate, verify and talk to the user; workers do the bounded pieces. Apply this to the invoked task and honor existing authorization without adding approval gates.

Start every worker this way in any harness.

```bash
python3 <this skill's folder>/scripts/worker.py run --role ROLE --cwd DIR --brief-file FILE
```

Below, `worker.py` means that full path. The role sets the vendor, model, effort and access from `roles.json`. Before the first launch, read your harness note in [hosts/](hosts/). Open the [launcher guide](references/launcher.md) one section at a time, when [Where to look](#where-to-look) or a step below names it.

## Rules that do not move

- **Who writes code.** Anthropic models write in existing code (`write`, `write-hard`). Gemini builds only new visual or self-contained work, inside a scratch copy (`build-new`). Astra implements realism-focused visualizations (`write-realism`). Every other OpenAI role is read-only. Sonnet is not used.
- **Your own edits.** An Anthropic orchestrator makes small or tightly coupled edits itself when a brief would cost more than the change. Any other delegates every edit to the appropriate writer.
- **Only you delegate.** Workers start no agents.
- **Worker limits.** The owner sets how many workers each orchestrator, and optionally the whole machine, may run at once. `worker.py status` shows the limits and live jobs. Never change or work around them. Launch only what you can brief well and verify. If the pool is full, use `--wait-for-slot SECONDS`, never your own queue.
- **Pool names.** From `wsl.exe`, a sandbox or a session `status` cannot identify, pass one session-wide `--pool NAME` on every `run` and `status`.
- **One call plus one follow-up per assignment.** A new session does not reset the count. Task size, rate limits, missing input or a broken environment do not justify escalation. Never rename work or cancel a run to gain an attempt.
- **A worker's report is not acceptance.** Rerun the acceptance checks and verify every finding before acting on it.
- **Seats change hands only by the fallback rules below.** Any other role that cannot run leaves its seat empty. Say so once and continue with what remains.
- **Project rules bind every worker.** If the launcher refuses a folder with "Project rule", use a copy that meets it. Never edit the rules file or work around it.
- **`roles.json` belongs to the user.** Never change it. Do not suggest changing a seat before it has twenty log entries, each a different run.
- **Never run the older `smart-delegate-codex` on the same task.**

## Start of every task

1. Run `worker.py roles` once. Before delegating, open your first reply with one line naming this skill, the available vendors, any out of allowance, and whether the role table is past its review date.
2. Size the task and state the tier in one line.
3. Handle small or tightly coupled work directly. Delegate separable work worth a brief.

## Size the task

- **Small.** Mechanical, or one file with strong tests.
- **Medium.** A feature with clear tests. Call it `medium-wide` when it changes a screen or something many callers use.
- **Large.** Cross-component, weakly testable, or hard to undo.
- **Critical.** Large, and a mistake could lose money or data or open a security hole. Every rule for large work applies.

Estimate before code exists. Once there is a diff, run `worker.py tier --cwd REPO --base REF` for the minimum tier. For a branch, `REF` is `"$(git -C REPO merge-base main HEAD)"`. For uncommitted work alone it is `HEAD`. Check the printed `base` and `scope`. You may raise the tier. Only the user lowers it. `tier` never prints `medium-wide` or `critical`, so those are yours to choose. When its reasons name security, payments or a data migration, say whether you chose large or critical and why.

## Roles

Use a role when its trigger fires. Most tasks need two or three.

| When | Role |
|---|---|
| An exact fact or extraction that direct search cannot answer | `lookup` |
| Logs, test output or bulk material to sort | `triage` |
| Unfamiliar code across files | `map` |
| A bug inside a known component | `diagnose-local` |
| A bug in an unknown place, or a performance problem | `diagnose-wide` |
| A bug unexplained after one diagnosis | The other diagnose role, plus `diagnose-third` on large work, in parallel |
| Large work with a technical approach to plan | `plan`, or plan it yourself |
| Large work with an open product or design question | `plan-open` |
| A finished plan for large work | `plan-attack` and `plan-ground` as separate assignments, then revise it yourself |
| A visualization, new or existing, with realism as a goal | `write-realism`, ahead of every other writing route |
| Changes to other existing code | `write` |
| A verified gap after `write` | `write-hard` |
| Other new visual or self-contained work | `build-new`, then `write` to integrate |
| A change ready for review | The panel below |
| A reviewer disagreement no test can decide | `tiebreak`, for one question |
| A user request for one vendor's or model's view | An advice role below |
| Clicking through the running app | `exercise` is not enabled. Do it yourself |

**Realistic visualizations.** This covers believable physical appearance or movement, including 3D scenes, simulations, animation, materials and lighting. Give Astra the workspace, files, references, intended behavior and observable acceptance checks, then verify the render. Respect the requested style and design system. Unrelated logic, ordinary UI, abstract charts and stylized visuals keep their usual routes. Split mixed work by file ownership. If Astra is unavailable, report the blocker. Never substitute a writer.

**Stalled bugs.** Each diagnostician returns one falsifiable hypothesis and its confirming test. Run those tests yourself and let the evidence decide. If `diagnose-wide` would run on its Opus fallback, use `diagnose-third` beside `diagnose-local`.

**Advice.** Read [Advice roles](references/launcher.md#advice-roles) first. For a named vendor use `advise-anthropic`, `advise-openai` or `advise-google`. For a named model use `advise-fable`, `advise-haiku`, `advise-sol`, `advise-terra`, `advise-luna`, `advise-carbon`, `advise-hydrogen` or `advise-helium`, only at the user's request. Advice has no fallback.

**New builds.** Read [Write roles](references/launcher.md#write-roles) first. Create the copy with `worker.py scratch --from REPO` (`--empty` for a clean folder) and pass its path as `--cwd`. Never merge it as written.

## Spend allowance well

- Raise effort within a role's range only on evidence, never to save a seat. No automatic maximum effort, fast modes or model tournaments.
- Keep `write` at medium effort until a semantic or cross-component gap is verified.
- Keep Fable for verified gaps and open design questions, never as a first call for routine work.
- Keep Astra for realistic visualization, critical reviews, plan attacks and stalled bugs.
- Conserve Antigravity allowance. Keep Neon at high effort for large and critical reviews, wide diagnosis and new builds.

## When a seat changes hands

The launcher moves work to a role's listed fallback only for exhausted allowance or a reader that twice gave no answer. A failure, timeout, scope violation or missing CLI never moves a seat. The receipt explains a move in `fallback_for`.

- Tell the user once per task which model was limited or silent and which seats moved.
- When a Google review seat runs on a fallback, say that the review had no Google reviewer. If `review-google` lands on Opus beside `review-anthropic`, say that two seats shared a model.
- If the user says a model is used up, run `worker.py limits --mark google --minutes N` (or `--mark anthropic:fable`).
- Pass `--no-fallback` when only that vendor will do, and report the empty seat.

## Review

| Tier | Reviewers |
|---|---|
| Small | Local checks only. `review-openai-quick` when you want a second look |
| Medium | `review-anthropic-light` and `review-openai-light` |
| Medium-wide | `review-anthropic-light`, `review-openai-light` and `review-google-light` |
| Large | `review-anthropic-light`, `review-openai-light` and `review-google` |
| Critical | `review-anthropic`, `review-openai` and `review-google` |

Each light seat looks for everything. The full seats divide it: Anthropic takes requirements, conventions and test coverage; OpenAI takes counterexamples, invariants, edge cases and error paths; Google takes callers, the same defect elsewhere and screenshots.

A reviewer may share the writer's vendor. The exception is medium work OpenAI wrote, where `review-google-light` replaces `review-openai-light`. Luna does not review.

1. Freeze a checkpoint and pause writes to the reviewed files. Write the checkpoint diff to a file under the working directory. You MUST pass that diff file with `--require-file` to every reviewer, because most cannot run `git diff`.
2. Run `worker.py panel --tier TIER --author-vendor VENDOR --task-id ID --checkpoint ID --panel-id ID` and pass its `run_flags` to every seat. Make each ID an opaque, nonprivate label, with no path, customer name or other private data. See [Labels on a run](references/launcher.md#labels-on-a-run). State the real author, which is `openai` for `write-realism`. Each round needs a new panel ID and checkpoint.
3. Launch the seats in parallel with the same requirements and test evidence. A reviewer is never the implementer or its resumed session.
4. For UI changes, render the affected screens yourself and give the images to the Google seat.
5. Verify each finding by test, reproduction or reading the cited line. Rejecting a cross-vendor finding needs a check you ran. Agreement is not proof.
6. Make small corrections yourself (Anthropic orchestrator) or send them to the responsible writer. Recheck with each reviewer's follow-up as a fresh, focused run with its earlier findings. Pass `--review-tier` only when the whole panel reruns.
7. If a light seat leaves a concrete correctness question open, send only that question to the full seat as a fresh handoff.

Report the `vendor` that ran, and call the review incomplete for any seat left empty.

## Briefs and launch

- Give the deliverable, current requirements, decisions, scope, evidence, acceptance checks and a stopping condition. Number the items, because OpenAI workers mark each one done or blocked. Leave out chat history.
- Pass guides (`CLAUDE.md` included) and long material with `--require-file`, kept out of `.cache` folders. Workers may not load your instruction or settings files, so state any restriction that matters.
- The launcher adds the access contract and project rules. Ask for the shortest complete report, normally under 500 words.
- Require each new test to fail on a named wrong version of the code, assert whole values, and pin clocks, settings and reference files.
- Run commands that need service keys or tokens yourself.
- Give writers that could overlap separate worktrees. Use Linux paths. Convert Windows paths with `wslpath`.
- Launch each worker as its own background command and wait for it to exit. Do not poll or start a duplicate.

## Read the result

Read the JSON receipt, then the run's `summary.md` once. Keep raw logs out of the conversation. If the receipt has `over_token_ceiling`, always record the overrun in the ledger, even on `reported_complete`. For any status except `reported_complete`, open [Statuses](references/launcher.md#statuses) before you act.

- `blocked`, `no_answer` and a first-call `limit_reached` normally use no attempt.
- `cancelled` allows one free continuation per assignment. A second cancel counts.
- Every other status uses the attempt. With `needs_attention` the report may be partial.

Inspect a writer's folder after any of these before another writer starts.

## Follow up once

A demonstrated failure or newly verified evidence may justify the one follow-up.

- **Resume** with `--resume-run RUN_DIR` when the worker's context is the asset. Examples are a missing fact, a cleared blocker, an unchanged review checkpoint or a cancelled run.
- **Start fresh** for independence, a wrong path, materially changed scope, corrected work, mostly stale context, or a different role, model or effort. Name the evidence in the brief.

A Google follow-up is always fresh. See [One follow-up](references/launcher.md#one-follow-up) before resuming.

## Close the work

Once a run's outcome is known, read [Recording an outcome](references/launcher.md#recording-an-outcome) and log it with `worker.py log --run RUN_DIR --outcome OUTCOME --note "why"`.

Size each call's time, steps and tokens for one verifiable deliverable. Keep a short ledger of deliverable, role, attempts, status, token overruns, moved seats and remaining allowance. Persist it only for handoff or compaction. An explicit user limit binds until the user changes it. Token ceilings are checked after the fact, so time and steps are the real brakes. Label any cost figure as an estimate.

## Where to look

`grep -n '^##' <this skill's folder>/references/launcher.md` locates each section from any directory. Links here are relative to that folder, not your project.

- Flags, effort, role limits. [Running a worker](references/launcher.md#running-a-worker)
- A blocked or surprising tier. [Sizing a change](references/launcher.md#sizing-a-change)
- Pool identity, waiting, memory. [The worker pools](references/launcher.md#the-worker-pools)
- What a writer changed. [Write roles](references/launcher.md#write-roles)
- Ignored, linked, large or sensitive files for Google. [Google read roles](references/launcher.md#google-read-roles)
- Worker tools, settings, missing variables. [Vendor launches](references/launcher.md#what-each-vendors-launch-does)
- Seat order, marks, spent follow-ups. [Fallback seats](references/launcher.md#fallback-seats)
- `stats` and panel coverage. [The outcome log](references/launcher.md#the-outcome-log)
- Project rule refusals. [Project rules](references/launcher.md#project-rules)
- Astra CLI errors. [Astra on Ubuntu](references/launcher.md#astra-63-on-ubuntu)
- Crashes, memory kills, truncated output. [Incident tracing](references/launcher.md#incident-tracing-on-ubuntu-and-wsl)
- Stuck processes or claimed folders. [How a worker ends](references/launcher.md#how-a-worker-ends-and-one-writer-to-a-directory)
- Role preferences and local verification. [evidence.md](references/evidence.md), [validation.md](references/validation.md)
