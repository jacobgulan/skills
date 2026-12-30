---
name: grill-me
description: Interview the user to stress-test a plan or design. Use when the user explicitly asks to be grilled or a workflow routes genuinely open decisions here. Not for routine work, a passing mention of grilling, or questions about the skill.
---

> **Adaptation.** Based on the `grill-me` skill in [mattpocock/skills](https://github.com/mattpocock/skills), reference revision `6634aff3416b6cd9cc6ac825ab68349096ff35eb`. Licensed under MIT, see [LICENSE](LICENSE).

Run a session with the `grilling` skill and follow its rules for depth, questions, and finishing. If `grilling` is not installed, say so and return the open decisions to the user or calling workflow.

An explicit request from the user, including one made inside a workflow, gets a thorough interview, but only within the scope and limits they asked for. For example, "grill me only on permissions" never reopens UI or storage. When a larger workflow sends you here without such a request, ask only about the decisions still open, then return to it.
