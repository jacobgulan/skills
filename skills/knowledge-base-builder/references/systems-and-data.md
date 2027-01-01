# Systems and data

Read this when the project runs or joins several systems, when two of them hold the same fact, or when something is renamed or replaced.

A knowledge base says what the tools do not show: what a thing is called, which copy is right, what depends on what, and since when. Use only the rows the project needs, and only where the answer is known.

| What you know | Where it goes |
|---|---|
| Which systems there are, what feeds what, and what people notice when one stops | Where a catalogue or a configuration database lists them, point to it and write only what it does not show. Otherwise one page in the area for how things are now (`technical/` in software), also for a link that no code here shows: there say who told you, and when. For each link: from, to, what, when, and what stops or goes stale when the first one is down. |
| Which system is right when several hold the same fact | A rule, one for each kind of fact ("the invoice address: Ledger"), naming every system that holds a copy. Put the fact under "When you touch X". |
| Who looks after a system | The area of the owner who decides that, linked from the systems page. At a handover: the date, and who keeps what came before it. |
| One thing with several names, or one name for two things | Terms ([rules-decisions-acceptance.md](rules-decisions-acceptance.md)). Everywhere else, use one of the names. |
| How a number or a key is built, changed, or never given out again | A rule. |
| Schemas, lists of fields, live inventories, lineage, the formula of a measure | The tool that keeps them: the schema, the catalogue, the configuration database, the metrics layer. Point to it ([operations.md](operations.md), "Another project or knowledge base") or export it into `generated/`; never copy it by hand. Only what it does not show stands here: what a field means to people, which of two to use. |
| Which personal or secret data may be kept where, and for how long | A rule. Where a migration or a setting carries it out, name the rule's ID in a comment there, and list that folder under `id_scan` ([growth.md](growth.md)). |

Say what one page has to do with another in the sentence that links them. No lists of entities and no kinds of links: each would be a second home for the same facts.

## When something is renamed or replaced

1. Search the whole project for the old name, in words: rules, terms, the systems page, `AGENTS.md`, questions, plans, and code to see what still uses it. Put right the pages; dated records, sources and the owner's quoted words stay. A name in code, a table or a setting changes only as a task of its own.
2. **Renamed:** it is the same thing. Use the new name, and keep the old one in its entry under Terms ("Depot: the stock program, called Stock until 1 January 2027"), because old tickets and the code still say it. A rule keeps its ID.
3. **Replaced:** it is another thing. Never write the old name as another name for the new one. Until the day comes both are true: at each place you found, write what holds until then and what holds after it; a rule elsewhere that says so does not help a reader who opens only this page. Set `stale_after` to that day on each of those pages: the check then brings them back, you ask whether the change really happened, and what no longer holds is taken out. What the old one is still needed for, such as earlier invoices, stays.
4. Write no more than the owner said. What the new one does differently, and what happens to the old one's data, is a question for them.
