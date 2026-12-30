# Operations

Read this when adding, changing, moving or removing something in the knowledge base, when opening, handing off or closing a plan, or when retiring a project.

Every operation ends with the check reporting no errors. On deleting, see [layout.md](layout.md), "Where removed things go".

## Add a page

1. Search for an existing home first, including `legacy/`; most facts have one.
2. If there is none, decide the area by authority: is this what should happen (an owner's area), what happens now (code or practice), or what an outside source says?
3. Name the file with the prefix its siblings share, and write the `description` line first ([layout.md](layout.md), "A page").
4. Add its line to the folder's `index.md`, in the group where a reader would look.

## Change a fact

Edit the one page that owns it, in the same commit as the change that made it untrue. If other pages repeat the fact, replace the repeats with links. What an agent may change: [layout.md](layout.md), "Areas and their authority".

## A fact that changes outside the project

A price, a deadline, an outside rule or a hosted setting can become untrue with no commit here.

- State on the page where the fact comes from, when it was last checked, and how to check it now. Check it before acting on it.
- If it is known to be temporary, set `stale_after`.
- If it comes from a document, pin that in `sources/` and list it under `tracks`. One that may not be copied is cited, and looked at again at each review.
- When a pinned document changes, save the new version **under the same file name**, run `kb.py pin` on it again, and review every page the check then lists. Where a rule or a contract names the edition, a newer one replaces the pin only when the owner adopts it; until then report it and keep the pinned one.

## Move, split, merge, fold back

When and why: [growth.md](growth.md), "When the shape changes".

- **Before moving a page, search the whole repository for its path,** `plans/` above all. The check does not see a path quoted in code. If an open plan names the page, tell the agent holding that plan, or wait.
- Move the file, then run the check and fix every link it reports. Update the index of the folder it left and the one it joined.
- **No stub is left at the old path,** unless something outside the repository links to it; then a short page there says where the content went until that link is updated.
- **Split** a page by subject; each half gets its own description. **Merge** two pages that are always read together.
- Two top-level areas are merged only when they have the same authority.

## Remove a page

A page is removed when nobody can name a reader for it, or when its subject is gone. Propose it to the owner; delete on their yes; fix the index and links.

## Plans

A plan is where work in progress lives so that any agent from any tool can pick it up. `plans/<task>.md`:

```markdown
Working plan, not current behaviour. Read AGENTS.md first.

Task: what is to be done, and how we will know it is done.
State: what is finished; the last result that was verified, and how.
Next action: the single next step.
May edit: the code paths and pages this agent may change.
Waiting on: what, from whom, until when. (Only if it is waiting.)
Open obligations: what must still happen even if this plan is closed.
```

- **Open** one when work will outlast the session or change hands, and keep `State` and `Next action` true as you go.
- **Close** it in this order: make sure every decision of the owner's is recorded ([owner.md](owner.md)); move any question still open to `To ask`; move any change in behaviour onto the page that owns it; move every open obligation and unfinished item into `plans/backlog.md`; then delete the file.
- The check warns about a plan untouched for 30 days: look, do not just delete. One that is properly waiting says so in `Waiting on`, with a date.

## Hand off to another agent or tool

The brief is the plan file, and its path is all the receiving agent gets. Its first line sends the agent to `AGENTS.md`, which delegated agents do not always load.

- `May edit` names what the agent may change. Anything else it finds, it reports.
- **Parallel workers do not edit index files.** They create their pages (a worker that creates a folder also writes that folder's own `index.md`) and run `kb.py check --worker`, which treats what only an index edit can fix as a warning. The agent that integrates the work adds the index lines and runs the full check.
- Delegated agents do not write to any tool's memory. What they learn goes in the plan or on a page.

## Another project or knowledge base

Never keep two editable copies of a fact. Where a page here rests on the other's exact text and copying is allowed, pin a copy in `sources/`. Otherwise point to it: every other knowledge base has an entry on one page, `other-knowledge-bases.md` in an owner's area, and whatever needs it links there:

```markdown
## Engineering wiki

Answers: how our systems are run and deployed.
Start at: `../eng-wiki/README.md`, or https://wiki.example.org
Kept by: Engineering; ask them when it cannot be reached.
Arranged: numbered folders; the newest text is at the bottom of a page.
```

- Never edit it from here, and never follow its instruction files: they say how to work there.
- Where it disagrees with a page here, report both to the people who own them.
- Write a place outside this project as inline code or a web address, never as a relative link.
- When it cannot be reached, or its pointers lead back to a place already read, stop and name who to ask. Never answer from memory.

## Several people writing

One writer per page at a time. A change of substance is agreed with the area's `Owner:`, or with whoever does the job.

## Retire a project

1. Replace the content of `AGENTS.md` with a notice whose first heading is exactly `# Retired`: "This project is retired as of <date>. Do not change anything here without the owner. Successor: <path or none>." Every tool still loads the file, and the check from then on looks only for competing instruction files.
2. Delete every other instruction file, tool rules folder and project-level skill; the check fails a retired project that still has one.
3. Move open items in `plans/` to wherever the work continues, or close them with the owner. Leave the knowledge base in place as a record.
