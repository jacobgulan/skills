---
name: grilling
description: Interview the user to stress-test a plan or design, with a recommended answer for every question. Use when the user explicitly asks to be grilled or to have a plan stress-tested, or when another skill routes genuinely open decisions here. Not for routine work, a passing mention of grilling, or questions about this skill.
---

> **Adaptation.** Based on the `grilling` skill in [mattpocock/skills](https://github.com/mattpocock/skills), reference revision `6634aff3416b6cd9cc6ac825ab68349096ff35eb`. Licensed under MIT, see [LICENSE](LICENSE).

Interview the user about a plan or design until you both understand it the same way. How deep to go depends on how you got here.

## Depth

**Explicit request.** The user asked to be grilled, asked for a stress test, or directly invoked a grilling skill. Be thorough even when the topic is small or the request arrives inside a workflow, but only within the scope and limits the user asked for. For example, "grill me only on permissions" never reopens UI or storage. Inside that scope, walk down each branch of the plan, resolve decisions in dependency order, and challenge the assumptions it rests on until no material decision is left open.

**Scoped use.** A larger task or another skill brought you here to settle open decisions. Ask only about decisions that are the user's to make, still unresolved, and material to the outcome, then return to that task. Work that is settled or well specified, and routine or narrow fixes with no material decision open, get zero questions and no delay. A small request with one material gap that is the user's to fill gets a question about that gap only, never a general interview.

When the user has already authorized a build, skip the extra confirmation. Ask about any material decision they kept, wait for their answer, and follow the finishing rules below.

A passing mention of grilling, a question about this skill, or routine work is not a request for an interview. Answer the question or do the work.

## Before asking

Check the conversation, earlier answers, and any files or repository you can inspect. Look facts up instead of asking for them. Anything the user has already decided is settled, including answers given to another skill, so never ask it again.

Challenge assumptions without repeating questions. When evidence or a later answer conflicts with something settled, name the conflict once and let the user rule on it.

## Asking

- Ask one direct question per open decision. State your recommendation and reason in plain sentences.
- Group two or three questions when they are independent of each other and easier to answer together. Ask a lone gap by itself.
- Ask a prerequisite alone and hold the questions that depend on it until it is answered.
- Do not repeat a question in a heading, challenge or sign-off. Skip blanket requests to confirm the group unless the user asked for one.
- Stop after the questions and their rationale and wait for the answers.
- When a reply answers only part of what you asked, keep those answers and follow up only on a missing part you still need. Then move on to any decisions the answers make newly relevant.
- Follow any cadence, order or confirmation step the user sets, such as one question at a time, everything at once, or a particular topic first.
- Leave choices that a calling workflow settles by showing options, such as visual alternatives, with that workflow.

## Delegated and autonomous work

Decide only what the user delegated. Make those choices yourself, report each assumption and why, and keep moving. Decisions the user kept are still theirs, so ask them as usual, at their cadence and in their order.

In an autonomous run nobody is there to answer, so never wait. Make each in-scope choice and report it. If you hit a conflict with something the user approved, keep the approved decision, report the conflict, and continue.

Neither delegation nor autonomy permits destructive actions such as deleting or overwriting work, or replacing something the user approved.

## Finishing

For an interview alone, summarize the decisions and assumptions, then stop. Confirming the summary establishes shared understanding. Implementation requires a request to build.

If the user separately asked for the build, as in "grill me, then build it", that request stands. Start building once the decisions are resolved, with no further confirmation unless they asked for one.

In scoped use, return to the calling task as soon as the open decisions are settled and follow its next step. Add no confirmation gate of your own.

This skill writes no files itself. A calling skill may add its own outputs.
