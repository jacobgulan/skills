---
name: knowledge-base-builder
description: Use when setting up, extending, reorganising, checking or retiring a project's knowledge base for AI agents - the AGENTS.md entry file, the docs folder and its indexes, rules, decisions, plans and handoffs - and when the owner states a rule or decision that later sessions must follow. Covers new and existing projects, code or not, and where a page, folder or fact should go.
compatibility: Needs Python 3.8 or later (standard library only). Git is expected; without it, change tracking falls back to file times.
---

# Knowledge base builder

One method for building and keeping a project's knowledge base so that agents from any vendor can read and write it, whether the project is a new app, an inherited codebase, a website, or research with little code.

## The idea

- **Write down what an agent cannot work out for itself:** the owner's decisions and rules, red lines, outside facts the project depends on, and the state of work in progress.
- **Learn it by talking about the project, and record it when it is said.** Nothing the owner decides waits for an interview or a sign-off.
- **Three kinds of truth, never merged by an agent.** Code and tests, or the people doing the work, say what happens now. The owner's rules and decisions say what should happen. Pinned sources say what the outside world says.
- **Every area has one index, and every page in an area is listed in exactly one.** A folder is created with its first real page.

## The layout

```
AGENTS.md                  loaded by every tool at the start of every session
docs/                      (named kb/ when docs/ is a published site)
  index.md                 every folder below, one line each
  <area>/                  product/ and technical/ by default for software
    index.md               authority, what belongs here, then its pages
    <page>.md
    references/<detail>.md read only when a page sends you there
    <sub-area>/            same shape; inherits the authority; nothing deeper
  decisions/               one file per decision; never rewritten
  sources/                 outside material; pinned, never edited
  generated/               built by a script; never edited by hand
  log/                     dated records; never current
  legacy/                  inherited pages nobody has checked yet
plans/                     work in progress and handoffs; deleted when done
  to-ask/                  one small file per question that waits for someone
  backlog/                 one per open item with no active plan
  friction/                one per mistake an agent made
tools/kb.py  kb_page.py    the check script and the page maker, copied from this skill
kb-overview/index.html     the knowledge base as one web page for people; made at every check, never committed
```

## How to use this skill

Review project commands before running them. Only use `--run-generated` when you trust the commands in `kb.json` and have permission to execute them. The ordinary check leaves them disabled.

1. **See what exists.** A project with no `AGENTS.md`, no knowledge base folder or no check command in `AGENTS.md` has not been set up: start with the onboarding page. Otherwise run that command and read the output. An open `plans/onboarding.md` means set-up stopped part-way: finish it.

   **If the owner only told you a rule or a decision,** do this and no more:
   - The project is set up: `AGENTS.md` says what to do, under "What the owner tells you". You need no page of this skill for it.
   - It is not: write it where the next session will look. Add one line to every instruction file the project has (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`), and make an `AGENTS.md` with that line if there is none: what they said, their reason if they gave one, `Source: owner, <date>`. Change nothing else in those files, make no others and run no check. Then offer the rest in one sentence.
2. **Pick the reference for the job** below. Open the others only where it sends you.
3. **Do the work in small edits,** by the rules in [references/layout.md](references/layout.md), "What a page says".
4. **Run the check and fix every error.** Warnings ask for a look.
   - Act on a warning about something your change touched; leave the rest for a review unless it is your task.
   - Change what a page in an owner's area says only to record what the owner has just decided (`acceptance.md` is yours to maintain). If the check asks for a review of one that still holds, run `kb.py reviewed` and tell them in one line. A broken link or path on it is fixed as usual.
   - If an acceptance run or a review is due, tell the owner in one line.
   - When the check and this text disagree, compare its version with `scripts/kb.py` in this skill. Never change a page to satisfy the older of the two; refresh the project's script as a change of its own.

| The job | Read |
|---|---|
| The owner decided something; find out what they want; when to push back | [references/owner.md](references/owner.md) |
| Write a rule, a decision record or an acceptance case; replace a decision; turn a repeated mistake into a rule or check | [references/rules-decisions-acceptance.md](references/rules-decisions-acceptance.md) |
| Set up a new project, or bring an existing one in | [references/onboarding.md](references/onboarding.md) |
| Write or fix `AGENTS.md`; run the check automatically; a competing instruction file; red-line enforcement | [references/entry-file.md](references/entry-file.md) |
| Where does this page, folder or fact go? Naming; the form of an index and a page; what a page says | [references/layout.md](references/layout.md) |
| A file is over a size limit; when to split, nest or fold back; settings in `kb.json` | [references/growth.md](references/growth.md) |
| Add, change, move, split, merge or remove a page; open, hand off or close a plan; point to another knowledge base; put the page for people on a website; retire a project | [references/operations.md](references/operations.md) |
| Where each tool looks for files; installing the owner's skills; agent memory | [references/tools-and-memory.md](references/tools-and-memory.md) |
| The project runs or joins several systems: which one is right, what feeds what, what stays in a catalogue or a schema; something is renamed or replaced | [references/systems-and-data.md](references/systems-and-data.md) |
| The project's product is itself a knowledge base or wiki | [references/product-kb.md](references/product-kb.md) |
| Periodic review; when to revise this standard | [references/upkeep.md](references/upkeep.md) |

## What needs the owner

Stop and ask.

- A choice between real alternatives that is theirs to make: what the project is for, or anything hard to undo.
- Changing or removing a red line, a rule or an accepted decision without their word, or adding one they did not state.
- Any disagreement between code or practice, the owner's rules and a pinned source.
- Deleting a page under the knowledge base folder. (You may delete plans you closed and your own memory notes.)

Do not ask about the rest: areas, indexes, file names, splits and settings are yours. No cap or threshold is raised to get past a warning.

## The check script

`scripts/kb.py` and `scripts/kb_page.py` in this skill are copied into each project's `tools/`. The check reports, and never moves, splits or deletes. With `kb_page.py` beside it, it also makes the page for people anew at each run: every page and how they link, and what waits for an answer, is under way or was decided ([references/layout.md](references/layout.md), "The page for people").

```
python3 tools/kb.py check             errors fail; warnings ask for a look
python3 tools/kb.py check --hook      a short report for a session-start hook
python3 tools/kb.py check --worker    for an agent that may not edit indexes
python3 tools/kb.py sync-index        show index lines that differ from page descriptions; --write repairs them
python3 tools/kb.py reviewed <page>   record that a page was read against what it tracks
python3 tools/kb.py inventory         list every agent-facing file
python3 tools/kb.py pin <file> --origin <url>   record a source's origin, date and hash
python3 tools/kb_page.py --open       make the page for people now and open it
```

Where `python3` is not found in a shell, run the same command with `python` or `py -3`.

A passing check means the knowledge base is well-formed, not that it is correct; the check prints what it cannot see.
