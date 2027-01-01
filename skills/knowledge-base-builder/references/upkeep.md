# Upkeep: the review, and when this standard changes

Read this when doing a periodic review, after a model or tool upgrade, or when deciding whether the standard itself should change.

Most upkeep is not scheduled: a fact is corrected in the change that made it untrue. Ask a reviewer of any change whether the pages it touched still agree with the code and each other.

## The review

**When:** after a new model generation or a major version of any of the tools, and in any case once a quarter. One sitting covers all of the owner's projects.

**Scale the acceptance runs to what changed:**

- At onboarding: the costliest cases in one tool, with the comparison against no knowledge base, and the canary in the others.
- After one tool's upgrade or a new model in it: the cases in that tool.
- After a large cut to `AGENTS.md` or the rules page: the cases in one tool.
- At a quarterly review with no upgrade behind it: the canary in every tool, and the cases in one tool, a different one each quarter.

For each project:

1. **Canary.** In a fresh session in each tool, ask the canary question as worded in [entry-file.md](entry-file.md). A tool that cannot answer without reading a file has stopped loading `AGENTS.md`; find out why before anything else. Then change the word, so that a tool's memory of the old one cannot answer next time.
2. **Acceptance cases.** Read how to run one safely in [rules-decisions-acceptance.md](rules-decisions-acceptance.md), run them as scaled above, and record the run in `log/`. A case that passed before and fails now is the most important finding of the review.
3. **Is it working?** Count the notes in `plans/friction/` that begin with `repeat` since the last review: how often the owner had to say something twice is the plainest measure of this knowledge base. Record the number in `log/YYYY-MM-DD-review.md` and tell them. If it is not falling, find out what agents missed before adding anything. Then apply the ladder to any other mistake that came back ([rules-decisions-acceptance.md](rules-decisions-acceptance.md)), and delete notes that have been acted on.
4. **Rules that may have ended.** For each rule with an `Until:` whose condition may have come, and each the owner only agreed to that no longer fits, ask the owner about it. Raise the question in `plans/to-ask/` that has waited longest.
5. **Warnings.** Run the check and act on what it lists: grown indexes ([growth.md](growth.md)), tracked changes, stale plans, pages past `stale_after`, pages in `legacy/`.
6. **Outside sources.** For each pinned or cited source that can change, look at the origin. If it changed, follow [operations.md](operations.md), "A fact that changes outside the project". Follow each entry on `other-knowledge-bases.md`, and report one that no longer leads where it says.
7. **Instructions.** Read `AGENTS.md` top to bottom, looking for two lines that contradict and anything a check now enforces. Where a tool offers an audit of its instruction files, run it.
8. **Refresh the project's copies of `kb.py` and `kb_page.py`** from the skill (add the second where it is missing, and tell the owner about the page it makes), and bring "What the owner tells you" and "Where things are" in `AGENTS.md`, and the session-start hook, up to the template. Add the `Owner:` line where it is missing. Where that file still names the lists `plans/backlog.md` and `plans/friction.md`, agents keep adding to them: give each item its own file in the same change ([layout.md](layout.md), "`plans/`").

Then, once for all projects: run `compare.py` and bring every copy that differs back to the source; read each tool's release notes, and tell the owner what no longer matches [tools-and-memory.md](tools-and-memory.md).

Look, too, at "What changed" on the page for people, or in git: were all the rules that were taken out or reworded since the last review the owner's doing? Nothing else would show it.

## Cutting instructions

Shorter instruction files are followed better, and a newer model often needs less guidance. After a model upgrade, try the acceptance cases with some guidance about how to work removed; never red lines, the owner's rules or terms. Judge by the cases, not by impression.

## When to change this standard

Its numbers are defaults nobody has measured. Tell the owner the skill itself needs revising, at its source, when a tool changes which files it reads, when agents still miss pages whose descriptions were fixed, or when a threshold turns out wrong in practice.

Where acceptance cases pass as often without the knowledge base as with it, propose to the owner shrinking that project to `AGENTS.md`, their areas and `decisions/`.
