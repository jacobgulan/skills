# When the product is itself a knowledge base

Read this when the project produces a wiki, a reference collection, compiled research notes, or any body of pages built from sources for people or agents to consult.

## Two zones

Keep the two bodies of text in different folders.

| | The working knowledge base | The product |
|---|---|---|
| Rules | Everything else in this skill | Its own schema, below |
| Who writes | Small careful edits; the owner approves removals | Agents write and merge pages through a procedure |
| Navigation | Hand-written indexes | Generated indexes, then search |

The product lives outside the working knowledge base folder (for example in `wiki/` or `content/`), or under a path listed in `exclude` in `kb.json`, where the check does not apply its page, index and size rules. "Write down only what cannot be worked out" does not apply there. The product's rule is: never restate a source without citing it.

## The product's schema

One page in the owner's area defines the product: what kinds of page exist, what each must contain, how a page cites its sources, and these procedures. Raw sources are pinned in `sources/`, or cited where they may not be copied.

- **Ingest.** A new source is read, the pages it affects are updated or created, and every page touched is recorded in a log. Pages are changed only this way.
- **Query.** Answers are drawn from compiled pages and cite them. A useful answer may be filed back as a page.
- **Lint.** A periodic pass looks for contradictions between pages, claims a newer source has replaced, pages nothing links to, and pages that keep growing while their sources do not.

Agents merge or delete product pages only where the owner has allowed it on the schema page, and the log records each change.

Where other tools should read the product, build it as an Open Knowledge Format bundle. Read the current specification first (`github.com/open-knowledge-format/open-knowledge-format`, `SPEC.md`), and record on the schema page which version it follows.

A hand-written index works to roughly a hundred sources or a few hundred pages. Past that, generate the indexes and add plain keyword search; nothing heavier until that has been shown not to find things.
