# Onboarding a project

Read this when a project has no `AGENTS.md` or no knowledge base folder, or has ones that were never organised.

## Before either path

- **The project is in git,** so that pages can be deleted safely and compared with the code they track. For a project that cannot be: [layout.md](layout.md), "Where removed things go".
- **Write `plans/onboarding.md` first:** the steps below, one line each. Take a line out when it is done. If the session ends early, the check shows the next one that set-up is unfinished, and the file says what is left.
- **Where other people work in the project too,** do this in a branch, and let them see what happens to files they use before it is merged.
- **Copy the two scripts,** `kb.py` and `kb_page.py`, from this skill's `scripts/` to `tools/` in the project; the second makes a page for people ([layout.md](layout.md), "The page for people"). Never overwrite a different file already at that path: choose another for the check, and use it wherever this skill says `tools/kb.py`, the hook included; `kb_page.py` keeps its name beside it, and there only the check makes the page.
- **Find out whether `docs/` is taken.** If the project publishes a site from `docs/`, the knowledge base folder is `kb/`: set `"kb_dir": "kb"` in `kb.json` before running anything, or the script will check the site. List the site's content folder under `exclude`.

## Talking with the owner

What the files do not show, only the owner knows: [owner.md](owner.md). Read that page and their files, then send your first question; open the other pages when you come to their step. Learning it runs alongside the steps below, and none of them waits for it. Record each decision as you hear it; the first rule creates the owner's area and `rules.md`. Do not ask the owner to approve folders, indexes or areas. What is still open goes in `plans/to-ask/`; `plans/onboarding.md` exists only while set-up itself is unfinished.

## A new project

1. **Make verifying cheap first,** once it is settled what will be made.
   - Code: one command each to format, type-check and test, working before any feature is generated.
   - A website: one command to preview it, and a way to compare a rendered page with what was intended.
   - Research or writing: every page that draws on outside material tracks its pinned source, or cites it. Whether the source supports the claim is asked of a second agent or the owner.
2. **Write `AGENTS.md`** from [entry-file.md](entry-file.md), with the session-start hook. `plans/` and the folders in it appear with their first file.
3. **Create each area with its first real page,** and write `index.md` for the area and for the knowledge base folder, whose line `Start here:` names what a newcomer reads first. Read [layout.md](layout.md) before writing the first one, and [systems-and-data.md](systems-and-data.md) where the project runs or joins several systems. Pin any outside material the rules rest on into `sources/`, or cite it where it may not be copied.
4. **Write the acceptance cases** from the situations the owner has talked through, and run them ([rules-decisions-acceptance.md](rules-decisions-acceptance.md)). With no costly rule yet, leave this until there is one.
5. **Run the check;** it is always the last step.

Do not write, on day one: an architecture overview, coding conventions, a style guide, or any folder that has no page yet. Conventions are earned, one noted mistake at a time.

## An existing project

1. **Can an agent build, test and run it?** Try each command. Where one fails or needs steps nobody wrote down, record what was tried and what happened in a plan file before repairing anything. Fix this first; nothing later can be verified without it.
2. **Inventory.** Run `python3 tools/kb.py inventory`. It lists every instruction file, every tool folder and every document, with sizes. Also look at each tool's memory for this project, and at instruction files in folders above it (report those to the owner; never change them). Give every item exactly one destination:

   | What it is | Where it goes |
   |---|---|
   | The existing `AGENTS.md` | Rewritten in place from the template; each line that still holds is kept, and the rest goes by this table |
   | A prohibition, whoever wrote it | `AGENTS.md` red lines, still in force; on the rules page only from the owner's own words, otherwise with a question in `plans/to-ask/` |
   | The owner's own notes, undated | Left where they are. What the owner confirms goes on a page; the rest is a question only where work depends on it. Where they say something private about a person, offer to take it out, and say that git still keeps the older version |
   | The owner's own dated words | Recorded as in [owner.md](owner.md), with their original date; where something newer suggests they no longer hold, a question in `plans/to-ask/` instead |
   | Someone's note of what the owner decided | A question for the owner, not an answer; it stays in `legacy/`, with a question in `plans/to-ask/` if the answer would change the work |
   | Open work, a handoff, a to-do list | `plans/`, or `plans/backlog/` |
   | A document describing the system, not yet checked | `legacy/`, untouched; one the owner calls wrong gets a first line that says so, and where the right facts are |
   | A second instruction file inside the project (`CLAUDE.md`, `GEMINI.md`, tool rules) | Its must-hold content moves into `AGENTS.md`, the rest goes by this table; the file is then deleted, or cut to the one line that [entry-file.md](entry-file.md) allows |
   | A project fact sitting in one tool's memory | The page that owns it; the memory note is then deleted |
   | A finished plan, an old transcript, a duplicate | Deleted, with the owner's yes |
   | `README.md`, a changelog, a licence, anything published to customers or the public | Stays where it is; it is not part of the knowledge base |
   | Committed tool settings that enforce something (deny rules, hooks), and project skills | Stay where they are; name each enforcing setting on its red line |

   Do not rewrite the old documents to fit the new shape, or sort them into areas on trust. Search the code and tests for each old file's name first.

   - **Where instruction files disagree,** carry over the stricter line, or, where neither is stricter (npm or pnpm), what the project does now. Move each file except `AGENTS.md` to `legacy/` as `old-<name>` so that no tool loads the looser one, and write the disagreement as a question in `plans/to-ask/`, unless the owner has settled it.
   - **A page that code or a test names stays where it is,** and so do the code and the test. Check it against the code, move it to its area, and update every path that names it in the same change. Until then the check reports it as outside any area.
   - **A word that the code and the people use differently,** or that stands for two things: ask the owner what it means here, and write that under Terms on the rules page. From a glossary that exists already, only such words move over, once the owner confirms them.
   - Move everything else into `legacy/` as it is.
   - Rename the old tree's own top `index.md` to `old-index.md`. Run the check and rename every instruction file it reports in `legacy/` to `old-<name>`; a tool loads such a file as soon as it reads anything in that folder. A rename never overwrites: if the name is taken, choose another.
   - Write a new `legacy/index.md` that says "Unverified; not current." and lists, one line each, the subjects the old folders cover, so a later session can find them.
3. **Write `AGENTS.md`, the areas and the indexes,** as in a new project. Deprecated patterns go in as pointers: "When you see X, do not copy it; the current way is Y."
4. **Write and run the acceptance cases, create `plans/`, then run the check,** as in a new project.

## A project with little or no code

The same steps. Choose its areas by [layout.md](layout.md), "Areas and their authority": the analysis of outside material goes in the area whose authority is `sources`, and what the owner decided to do about it is a rule. A mistake of judgement becomes an acceptance case, not a check. The finished output (a report, a memo, the site itself) lives outside the knowledge base folder.

## When onboarding is done

- `python3 tools/kb.py check` reports no errors, in each shell the owner uses for this project (WSL and Windows, for example), with whichever Python command works there.
- A fresh session in each tool answers the canary question without reading or searching a file.
- The costliest acceptance cases, if there are any yet, have been run in one tool and recorded.
- `plans/onboarding.md`, if there was one, is deleted. What needs a fresh session (the canary, the cases) and cannot be run now is a file in `plans/backlog/`; it does not hold set-up open.
- The owner has seen, in a few plain lines, the rules you recorded as theirs, so they can correct one. It is not a sign-off. Tell them too that `kb-overview/index.html` shows all of it in a browser and keeps itself up to date, and, where the project is on GitHub, ask once whether it should also be a website ([operations.md](operations.md), "Put the page for people on a website").
