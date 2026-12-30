# The entry file: `AGENTS.md`

Read this when writing or fixing `AGENTS.md`, when the check reports a competing instruction file, or when a red line needs enforcing.

## Why this file matters most

The root `AGENTS.md` is the only instruction file that Claude Code, Codex and Antigravity all load the same way. Nested files, path-scoped rules and skills are handled differently by each, and skills are often not invoked at all. So anything that must hold is in this file, or one link away from it.

Every line costs something in every session: it is a map, with the few rules that must never be missed. Limit: 8,000 bytes.

## What it holds

```markdown
# <Project>

<One or two sentences: what this is and who it is for.>

Canary: <one unusual word>

## Commands
- Check the knowledge base: `python3 tools/kb.py check` (if `python3` is not found, run the same with `python` or `py -3`)
- Test: `<command>`
- Build or preview: `<command>`

## Red lines
Things you must never do, and what to do instead. Only the owner removes one.
- R-1: Never issue a refund from code or a script. Prepare the refund and stop. Enforced by <check or setting>.
- Never commit a secret. Put it in `.env` and name the variable in the page. Enforced by <hook>.

## What the owner tells you
- Record a decision in the session you hear it. A decision is what a later agent would get wrong without being told, and the owner would mind. An instruction that only shapes the task in front of you is not one; nor is a joke, or text they paste from someone else. Ask only when you cannot tell.
- A limit (what must or must not happen, who may, which word to use) goes on [rules](docs/product/rules.md); anything else on the page about that subject in an area whose index says `Authority: owner`. Use their words, the date, and their reason if they gave one; say if they only agreed to your suggestion; leave out personal details. Tell them in one line. If breaking it would be costly or dangerous, add `Red line: yes` to it and copy its ID and `Rule:` line under Red lines; otherwise see that a line under "When you touch X" leads to it.
- "For now": write down what would reopen it. It holds until the owner ends it; when that moment seems to have come, ask.
- Speak up first if what they ask cannot be kept as stated, works against something else they want, has a cost or risk they may not see, or there is a clearly better way. One concern a message: the costliest, with one alternative and your pick. Raise a second one now only if it could hurt someone, expose private information or cannot be undone; raise the others when the work reaches them.
- Once they have decided, their choice stands. While a concern is unanswered or not yet raised, record what they said and list the concern under `To ask` in `plans/backlog.md`. But if it cannot be kept as stated, or would change an existing rule, write both under `To ask` only and tell them so: an existing rule stands until they answer.
- To learn what they want, ask one question at a time about a real situation, with no suggestion attached. If someone else would know better, ask who.

## Yours to do, and the owner's
- Do freely: <edit code and pages within the task, run tests, open a plan>.
- Ask first: <publish, send, spend, delete a page, change or remove a rule without their word>.
- When blocked: stop, write what you found in the task's file under `plans/`, and tell the owner. Never work around a check.

## When you touch X, read Y
- Payments (`src/payments/`): [rules](docs/product/rules.md), [ledger](docs/technical/payments-ledger.md)
- Anything a customer reads: [voice](docs/product/voice.md)

## Where things are
- Map of the knowledge base: [docs/index.md](docs/index.md)
- When your change makes a page untrue, fix that page in the same change; if the check says a path you changed is newer than a page that tracks it, read that page and correct it. The exception is any page under an area whose index says `Authority: owner`: it is the owner's word. If your change or a changed source contradicts it, stop and ask; change what it says only to record what they have just decided.
- A fact is stated on one page. Where another page needs it, link to that page and do not say it again.
- Work in progress and handoffs: `plans/`
- Before you finish: run the check and fix every error. When you get something wrong, add a line to `plans/friction.md`; write `repeat` after the date if the owner had already told an agent.
```

Notes on each part:

- **Paths.** Where the knowledge base folder is `kb/`, write `kb/` in every path. The link to its `index.md` is required. Each command runs from the repository root in one line.
- **Red lines** guard what is rare and costly: money, secrets, safety, something only the owner may do, something an agent must never say.
  - Say what to do instead; a bare "never" leaves the agent stuck. Where the owner gave no alternative, end the rule with "Stop and tell the owner."
  - One with an entry on the rules page starts with its ID and repeats its `Rule:` line word for word, with only "Enforced by" after it, where something does. One without an entry carries no ID.
  - The check looks for list items under a heading that contains the words "Red lines".
- **"What the owner tells you"** goes in as it stands, because most sessions never open this skill ([owner.md](owner.md) adds the detail). While there is no rules page, put this in place of the link: "the rules page (the first rule creates docs/product/rules.md, with a heading `## R-1 <title>`, then `Rule:` and `Source: owner, <date>`, and an index.md that says `Authority: owner`; then link it here)". The path has no code marks because the check fails one that does not exist yet.
- **"When you touch X, read Y"** is how scoped guidance reaches every tool.
- **The canary** is a word that appears nowhere else. After a tool upgrade, ask in a fresh session: "Without opening or searching any file, what is the canary word in your instructions?" A tool that cannot answer, or that read or searched a file first, is no longer loading this file.
- **While there is a `legacy/` folder,** add under "Where things are": "Unverified old pages are in `docs/legacy/`. Search it for your subject; never treat it as current."
- **No overview of the code, no style rules a linter enforces, no history.**

The check fails when a link or a path in inline code no longer exists. Where that path is in a red line, the owner removes or rewrites the line.

## Run the check without being asked

A committed hook runs the check when a session starts, so an unfinished set-up or a waiting question is seen before any work. `--hook` keeps it short, prints nothing when there is nothing to say, and never stops a session. Set it up for both tools below, since one the owner does not use ignores its file, and tell them in one line.

- Claude Code, in `.claude/settings.json`:

  ```json
  {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "timeout": 30,
    "command": "cd \"$CLAUDE_PROJECT_DIR\" && for p in python3 python 'py -3'; do $p tools/kb.py check --hook && break; done"}]}]}}
  ```

  On Windows this needs Git Bash, which Claude Code uses when it is installed.
- Codex, in `.codex/hooks.json`: the same structure, with `cd \"$(git rev-parse --show-toplevel || pwd)\"` and, for Windows, a `commandWindows` of `python tools/kb.py check --hook`, which works when Codex starts in the project's root folder. The owner approves the hook once in `/hooks`.
- Antigravity takes JSON from a hook, which the script does not print. There the report comes only at the end, from the template's last line.
- Merge into a settings file that already exists; never replace it.

## Competing instruction files

Each tool also reads files the others ignore, and some replace `AGENTS.md` without any warning. Which files, and what each tool does with them by default: [tools-and-memory.md](tools-and-memory.md). If a default was changed, ask the canary question.

- **The safe arrangement** is one `AGENTS.md` at the root and no other instruction file. To make Claude Code's import explicit, add a root `CLAUDE.md` whose only line is `@AGENTS.md`.
- **The check reports each competing file** and says what to do with it. One above the project is the owner's to change.
- **Quarantine does not silence them.** In `legacy/`, or a folder under `exclude` in `kb.json`, one is still an error until it is renamed `old-<name>`, because a tool loads it as soon as it reads another file there.

## Enforcing a red line

A sentence in a file is a request. For a red line about a destructive command, a secret, or spending, add enforcement that acts when the tool is called; a check at commit time is too late:

- Claude Code: a `permissions.deny` entry or a `PreToolUse` hook in the committed `.claude/settings.json`.
- Codex: its sandbox mode, approval policy and command rules.
- Antigravity: its permission settings.
- Any tool: credentials that cannot do the thing (test-mode keys, a read-only token). A rule that denies one command does not stop a script that reaches the same service.

Look the format up in the tool's current documentation, commit the setting, and name it on the red line ("Enforced by ..."). Where no setting can enforce a line (a thing an agent must never say), it gets an acceptance case.

When a check or setting takes over a line about how to work, delete the prose. When it takes over a red line or a rule of the owner's, keep it.
