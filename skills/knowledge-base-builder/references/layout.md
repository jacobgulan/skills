# Layout: where things go, and how they are named

Read this when deciding where a page, folder or fact belongs, how to name it, and what a page says.

## Two kinds of folder

| | Indexed folders (areas) | Kind folders |
|---|---|---|
| Which | `product/`, `technical/`, or areas named for the project's subject | `decisions/`, `sources/`, `generated/`, `log/`, `legacy/` |
| Used by | Reading the index and picking a page | Searching, or following a link |
| Index | One `index.md` each, checked by the script | None (`legacy/` has one that says "unverified") |
| Pages describe | How things are now | A moment, a decision, or someone else's text |

No page sits loose in the knowledge base folder.

## Areas and their authority

Each top-level area states what its pages answer to, which decides who is wrong when two things disagree.

| `Authority:` | The pages say | When the page and the thing it answers to disagree |
|---|---|---|
| `owner` | What should happen: rules, intended behaviour, acceptance cases | The code or the practice is wrong. Report it. Never edit the page to match. |
| `code` | What the system does now, where the code alone does not show it | The page is wrong. Fix it in the same change. |
| `practice` | How people really do the work, where there is no code to show it | The page is wrong. Confirm with whoever does the job, then fix it. |
| `sources` | What outside material says, and the project's analysis of it | The page is wrong if it misstates the source. If the source itself changed: [operations.md](operations.md), "A fact that changes outside the project". |

- **Choosing the areas,** for any subject: list the questions readers will bring, and for each one ask who or what settles it. Start with one owner's area for each person or body that decides, and at most one each for practice and for sources; group subjects under headings inside it. Someone who only does the work is not one who decides. Name each area in the readers' words. Ask the owner only who settles a subject, where that is unclear.
- Software comes out as `product/` (owner) and `technical/` (code); a team as its rules (owner), how the work is done (practice) and its suppliers' terms (sources).
- **Where more than one person decides,** each area's index has the line `Owner: <role>` under `Authority:`. For that area, "the owner" in this skill means that role. `AGENTS.md` says who settles a dispute between two of them; what holds for all of them (shared words, pointers, acceptance cases) goes in that person's area.
- A disagreement **between** authorities is never settled by an agent: report it to the owner.
- A page's own claim to be the authority does not count. A newer page wins only over one under the same authority, and only where it says what it replaces; otherwise report both.
- A subject with both kinds of page (the refund rule, and how the refund code works) has one in each area, linked to each other.

## The index file

One file per indexed folder, named `index.md`, with no `README.md` beside it.

```markdown
# Technical

Authority: code
Belongs here: how the system works now, where the code alone does not show it.
Does not belong: what it should do (product/), outside material (sources/).

## Payments
- [Ledger](payments-ledger.md): How money movements are recorded; read before changing balances.
- [Webhooks](payments-webhooks.md): How provider events are received and retried; read before touching an endpoint.

- [operations/](operations/index.md): deploying, backing up and recovering.

See also: [refund rules](../product/rules.md)
```

- The `Authority:` line is required in a top-level area. A sub-area inherits it and may not declare a different one; in an owner's area it repeats the line.
- Each page line is a link, then the page's own `description`, word for word; `sync-index --write` repairs the lines and adds a missing page beside those that share its prefix.
- Group lines by hand, under headings for the task a reader has. In each group they stand in the order of their file names, and a new line goes in its place: two branches that both add at the end always clash.
- An index holds no rules of its own, and lists only the pages in its own folder. A "See also" link to another folder is allowed.

The top `index.md` lists every folder that exists and no pages, one list line each, starting with the folder (`- [product/](product/index.md): ...` for an area, `- log/: ...` for a kind folder). Whoever creates a folder adds its line in the same change. Under the list stands one more line, `Start here:`, with links to the pages a newcomer should read first, three at most.

## A page

```markdown
---
description: How money movements are recorded; read before changing balances.
also: bookkeeping, account balance is wrong, where did the money go
tracks: [src/ledger/, docs/sources/fee-schedule.pdf]
---
```

- `description` is required: one line saying what the page is and when to read it. If it needs "and" to join two subjects, the page is two pages.
- `also` is optional, and worth its line on any page people look for: three to eight words or short phrases that someone would type who does not know the title, and that the page itself does not use (the everyday name, what goes wrong, what they want to get done). The search on the page for people finds words, not meaning, and so does an agent's; this is what lets "got married" find the page on account names.
- `tracks` is optional: the files and folders the page depends on, written from the project root (a link, by contrast, is written relative to the page it is on). A folder takes in everything beneath it except links and build or dependency folders (`node_modules`, `dist`, `.venv` and the like); name one of those in the path to track it. When a tracked path changes after the page did, the check asks for a review. One that no longer exists is an error.
- `reviewed:` is written only by `python3 tools/kb.py reviewed <page>`. Run it when the check asks for a review and the page needs no change; the warning returns when a tracked path changes again. Never type the value.
- `stale_after: YYYY-MM-DD` is only for a temporary fact (a price valid this quarter, a workaround until a release, a program that another replaces on a day). The check warns once the date passes.
- Frontmatter is single-line `key: value` pairs and simple lists.
- File names are lowercase words joined by hyphens. Links and tracked paths match the name on disk exactly, letter case included. **The second page on a subject shares a prefix with the first** (`payments-ledger.md`, `payments-webhooks.md`), which is what lets the script name a folder when one is needed.

### What a page says

These hold for every page and every line added to one.

- Write down only what cannot be worked out from the code, the project's files or a pinned source (a saved copy of outside material, with where it came from). Read the repository before describing it.
- Docs and comments describe what the system does now. They never tell the story of the change: no "added", "new" or "as per the plan", and no ticket or phase names. A decision record and a dated log are the exception: recording what happened is their job.
- One home for each fact. Link to a published standard or a source; never restate it.
- Map, then summary, then detail. Entry files stay under the project's size limit, or 100 lines where it sets none, and point to the rest. Every page opens with what it is, when to use it and how.
- Before adding a line to a page, change or remove any line on that page that is wrong, says the same thing, or can be worked out from the code or a source. Never remove a line only to shorten a page. Only the owner removes a red line (something the owner has said must never be done) or an owner's rule. Edit the lines that are wrong; never regenerate a whole page. If nobody can name a reader for a page, propose removing it. Do not delete pages yourself unless the project's own rules say you may.
- A date nobody tests is not evidence that a page is current. Name something that can be checked: a path, a command, a rule's ID, a pinned source.

## `references/`

A folder under an area for the project's own detail: long tables, worked examples, a format that is described nowhere else.

It has no index, does not nest, and never sits at the top level. Every file in it is linked from at least one page. Outside material goes in `sources/` instead.

## Kind folders

**`decisions/`** One file per decision, named `YYYY-MM-DD-short-title.md` (a date, never a running number, so two agents cannot collide): [rules-decisions-acceptance.md](rules-decisions-acceptance.md).

**`sources/`** Other people's material that a rule or a page rests on: a regulation, a contract, a specification. Never edited.

- Pin each file with `kb.py pin <file> --origin <url>`. The check fails if a pinned file changes.
- In a project also checked out on Windows, add `<kb>/sources/** -text` to `.gitattributes`, or git changes line endings.

**`generated/`** Files built from the code or data by a script (a schema dump, an API listing). Each opens with `Generated by <command>; do not edit`; one that cannot carry such a line (JSON, for example) is listed with its command under `generated` in `kb.json`, and `kb.py check --run-generated` compares the two. The command must run in every shell the project is checked from.

**`log/`** Dated records: a verification run, an incident, an acceptance run. Named `YYYY-MM-DD-short-title.md`, each opening with `Dated record; not current.` Nothing in `log/` is cited as how things are now. A long message from the owner may be kept, without personal details or anything told in confidence, as `YYYY-MM-DD-owner-<subject>.md`; what it decides still goes on a page in an area, or in a decision, that links to the record, and the check reports one with no such link.

**`legacy/`** Inherited pages nobody has checked. Its `index.md` says they are unverified and lists the subjects the old pages cover, so they can be found. **Whenever you work on a subject, search `legacy/` for it.** A page leaves when work depends on it: check that one page against the code or the owner, then move it into an area, or delete it with the owner's yes.

## `plans/`

Work in progress lives outside the knowledge base folder, so that a plan is never mistaken for how things are ([operations.md](operations.md)).

- `plans/<task>.md`: one file per piece of work or handoff.
- One small file per item in the three folders below, so that people and agents who work at the same time do not edit the same file. Name it in a few words (`shared-phone-login.md`), write the item as plain text, and delete the file when the item is settled. A folder appears with its first item and may disappear with its last.
  - `plans/to-ask/`: questions that wait for someone ([owner.md](owner.md)). The check prints them as one list.
  - `plans/backlog/`: open items that have no active plan. Capped; when it is full, the owner drops or schedules items.
  - `plans/friction/`: each time an agent got something wrong, named `YYYY-MM-DD-<words>.md`. Never a home for what the owner decided.
- A project set up earlier may keep these as lists in `plans/backlog.md` (questions under a `To ask` heading) and `plans/friction.md`. The check reads both forms. Put new items in files, and move an old one when you touch it.

## Where removed things go

Git history is the archive, so keep no `archive/` or `completed/` folder; old material left in view gets reused as if it were current. Commit a file before deleting it. In a project that cannot be in git, anything this skill says to delete moves to an `archive/` folder at the project root instead, an instruction file as `old-<name>` so that no tool loads it.

## What does not go in the knowledge base

- **Procedures an agent repeats** (how to release, how to run an audit) are skills.
- **Documentation published to users or customers** lives in its own folder with its own rules.
- **A generated overview of the repository.** The one for people is below, outside this folder.
- **Binary assets** may sit in a subfolder beside the pages that use them; the check ignores a folder with no markdown in it.

## The page for people

`kb-overview/index.html` is the knowledge base as one web page, for the owner and for anyone new: all subjects on a ring with the links between their pages, every page in full, and what waits for an answer, is under way or was decided. `kb.py check` makes it anew at every run when `kb_page.py` stands beside it. A project that does not want the page leaves that script out.

- **Nobody edits it, and agents do not read it.** A wrong sentence on it is a wrong sentence in a file: fix the file.
- **It is not committed.** Its folder tells git to ignore it, so branches never clash over it. A colleague gets it from their own first check.
- **It holds everything the pages say.** Whoever has the file can read all of it, so send or publish it only when the owner says so ([operations.md](operations.md), "Put the page for people on a website").
- **It reads best when the files keep these forms:**

| On the page | Where it comes from |
|---|---|
| A subject, its folders, and who has the last word there | An area, its sub-areas, their `Belongs here:` lines; `Authority:` and `Owner:` |
| The lines between pages, and "Goes with" | The links in the text. Where a reader would want to go on to another page, link it |
| What a page holds, and when to read it | Its `description`, before and after the semicolon |
| What a search finds | Every word of every page, rule, question and task, and the words under `also` |
| "Start with these" | `Start here:` in the top index |
| The order of pages | `purpose`, `overview`, `parts` and `start` first, then by title |
| A question, and who can answer it | "<who>, before <what>: <question>" |
| Steps; tiles | A numbered list; a list of two to six short items that each begin with a name in bold |
| A drawing | A small `mermaid` flowchart. Other diagrams appear as text; pictures of the project up to 400 KB are shown |
