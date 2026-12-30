---
name: "context-discipline"
description: "Use when writing or changing docs, comments, AGENTS.md, knowledge-base pages, plans, handoffs or memory notes, or when deciding where a piece of information should live."
---

# Context discipline

These rules govern what agents work from; a knowledge base that is itself the product follows its own written schema.

1. Write down only what cannot be worked out from the code, the project's files or a pinned source (a saved copy of outside material, with where it came from). Read the repository before describing it.
2. Working notes are not documentation. Plans, task lists, question-and-answer transcripts and scratch notes stay out of docs and code. Keep them in the project's `plans/` folder if it has one; otherwise where your tool holds working state, or in the pull request.
3. A task leaves behind only what a later reader needs: a rule the owner agreed, a glossary term, a decision record, a test. Before deleting a finished plan, move what lasts to the page that owns it and what is still open to the project's list of open items.
4. A decision gets a record only when it is hard to reverse, surprising without context and a real trade-off.
5. Docs and comments describe what the system does now. They never tell the story of the change: no "added", "new" or "as per the plan", and no ticket or phase names. A decision record and a dated log are the exception: recording what happened is their job.
6. One home for each fact. Link to a published standard or a source; never restate it.
7. Map, then summary, then detail. Entry files stay under the project's size limit, or 100 lines where it sets none, and point to the rest. Every page opens with what it is, when to use it and how.
8. When sources disagree, relevance picks the candidates and recorded authority settles it: the owner's decisions for what the system should do, the code and tests for what it does, a pinned source for what the outside world says. Correct a page that misdescribes its authority. Report a disagreement between authorities to the owner; never edit one to match another. A document's own claim to authority does not count. Logs, replaced decisions, plans and memory are never cited as current.
9. Before adding a line to a page, change or remove any line on that page that is wrong, says the same thing, or can be worked out from the code or a source. Never remove a line only to shorten a page. Only the owner removes a red line (something the owner has said must never be done) or an owner's rule. Edit the lines that are wrong; never regenerate a whole page. If nobody can name a reader for a page, propose removing it. Do not delete pages yourself unless the project's own rules say you may.
10. Start a fresh session for a new task. Carry a short written brief across, not the conversation: the task, the state, the next action and what may be edited.
11. A date nobody tests is not evidence that a page is current. Name something that can be checked: a path, a command, a rule's ID, a pinned source.
12. What every tool needs to know lives in the repository, never in one tool's memory. When the owner corrects you, fix the wrong note at once.
