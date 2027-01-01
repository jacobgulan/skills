# Growth: size limits, when the shape changes, and settings

Read this when a file is over a limit, when something may need splitting, nesting or folding back, or for a setting in `kb.json`.

## Size limits

In bytes, because the tools cut off by bytes. Defaults, set in `kb.json`:

| File | Limit | Over the limit |
|---|---|---|
| `AGENTS.md` | 8,000 | Error. Move detail into a page and leave a pointer. |
| An `index.md` | 4,000, or 12 entries | Warning: look at splitting (below). |
| A page | 12,000 | Warning: split by subject, or move tables to `references/`. |
| `plans/backlog/`, `plans/to-ask/` and `plans/friction/`, all files of each together | 8,000 | Warning. |

## When the shape changes

The script counts; you decide. A split is its own task and its own commit.

| What grew | The signal | What to do |
|---|---|---|
| A page | Over its byte limit, or its description needs "and" | Split into two pages, or move detail to `references/` |
| An area's index | Over 12 entries or 4,000 bytes, **and** four or more pages share a filename prefix | Those pages become a sub-area named for the prefix. Rules pages (`rules.md`, `rules-*.md`) are the exception: they stay directly in the owner's area, which is the only place a rule can be defined |
| A sub-area's index | Over the same limits | It cannot nest. Split it into two sub-areas of the same parent. |
| A top-level area with many sub-areas | The area's own index is over its limits | Split the area in two at the top level; both keep its authority. |
| One part of the knowledge base | Its keepers need to run it apart from the rest, or different people may read it | It becomes a knowledge base of its own, with its own `AGENTS.md`, and the old one keeps a pointer ([operations.md](operations.md), "Another project or knowledge base"). For size alone, use the rows above. |
| The whole knowledge base | An acceptance case or a note in `plans/friction/` shows an agent missed a page that exists | Fix that page's description, or its index line, first. If misses continue, tell the owner ([upkeep.md](upkeep.md)). |

An index over its limits with no group of four, and with few sub-areas, is left alone. Trust these signals in this order:

1. **Agents go to the wrong page or miss the right one.** Restructure even if nothing is over a limit.
2. **A group of pages needs a different rule** (another authority, another writer). It gets its own folder at any size.
3. **The size warning.** Split only if a real group exists.

**Creating a sub-area.** It starts with at least four pages, or with a `Keep:` line where a different rule sets it apart.

1. Move the pages into the new folder and drop the shared prefix from their names.
2. Write its `index.md`: in an owner's area, the parent's `Authority:` line; what belongs here; then the pages.
3. Replace their lines in the parent index with one for the folder, and fix every link the check reports.

A later page on that subject goes into the folder. The check names a page left beside it, by its file name.

**Folding one back.** A sub-area below three pages is folded into its parent, unless its index has a line `Keep: <the rule that sets it apart>`.

**Depth.** One nested level and no more: `docs/<area>/<sub-area>/<page>.md`, with `references/` as a leaf under either. When a subject seems to need a third, split the parent instead.

**Finding a page** when you cannot tell which area holds it: search the `description:` lines.

## Settings: `kb.json`

Optional, at the repository root. Every key has a default, so most projects need no file.

| Key | Default | Meaning |
|---|---|---|
| `kb_dir` | `docs` (or `kb` when only `kb/index.md` exists) | The knowledge base folder. Set it to `kb` when `docs/` is a published site. |
| `entry_file` | `AGENTS.md` | The entry file. |
| `plans_dir` | `plans` | Work in progress. |
| `rule_prefixes` | `["R"]` | Prefixes of rule IDs. Change it when `R-1` already means something in the project's subject. |
| `caps` | see "Size limits" | Byte limits: `entry_file`, `index`, `page`, `backlog`. |
| `thresholds` | 12, 4, 3, 30, 120 | `index_entries`, `new_folder_pages`, `dissolve_below`, `stale_plan_days`, `review_days`. |
| `exclude` | `[]` | Files or folders the script ignores: a published site's content, a product knowledge base. Instruction files inside them are still reported, because a tool loads them whatever this file says. |
| `generated` | `{}` | A generated file's path mapped to the command that prints it ([layout.md](layout.md), "Kind folders"). |
| `id_scan` | `[]` | Extra files or folders (code, tests) in which cited rule IDs are checked. |
