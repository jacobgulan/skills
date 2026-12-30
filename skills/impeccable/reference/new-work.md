<!-- Modified from pbakaus/impeccable 4.13.16 (Apache-2.0). See PROVENANCE.md for the changes. -->

# New visual work

Use this flow for a new surface or replacement visual identity. PRODUCT.md owns product truth, DESIGN.md owns durable visual decisions, and a surface brief holds route strategy. Equivalent project docs, approved artifacts, or a precise request stand in for any of them: a missing filename never gates the work, forces an interview, or requires new collateral. Use [init.md](init.md) only for a material product-context gap or a requested durable record (never for missing DESIGN.md).

## 0. Local rules: these win

User and project constraints beat everything below, in [new-work-world.md](new-work-world.md), [new-work-comp.md](new-work-comp.md), and [visualize.md](visualize.md), and in anything a script prints (PRESENTATION, NEXT, MODE RULES routing). Absolutes there ("never skip", "no substitute", "contract violation") hold only inside the route chosen here. Preserve the system, tokens, terminology, assets, and behavior unless a change is authorized, and invent no requirement the user or project did not state.

Pick the selection route once, from what is already decided, before step 2:

| Situation | Questions | Visual selection |
|---|---|---|
| Fix, narrow, specified, or settled work; a local extension | None | None. Build it. |
| Specific approved design: an approved comp, canvas or MagicPath design, spec, or a direction pinned whole | None unless a material gap blocks the build | None: no roll, no board, no comp round. The approved design is the contract (`seed: none (pinned)`); an approved comp may still build comp-led via `build-phase start --comp`. |
| Established brand, layout genuinely open (whole new page, screen, or flow) | Material gaps only | The native surface round (step 3). A fixed brand does not fix the layout; a fixed layout does not reopen the brand. |
| New product, new brand, or major redesign, genuinely open | Discovery (step 2) | The native direction round ([new-work-world.md](new-work-world.md)) by default. |
| The user asks for an interview, exploration, or to see alternatives | As asked | As asked, at any scope, including the rows above. |
| Delegated or unattended: the user handed over the design decisions, or nobody can answer | None | You choose; see below. HOW_WE_BUILD: skip-layouts skips surface rounds the same way. |

- **Adaptive interview.** Ask only about material gaps the project, approved artifacts, and the request leave open. Group two or three related questions in one round (one question when there is one gap), wait for the answer, and never ask the same thing twice or re-ask what an artifact settles.
- **Delegated or unattended.** Decide and record the assumptions in the brief or the final report. Never block on an interview, a decision page, a picker, a preview server, a comp approval, or a save-this-preference question. Where the seed can run (canonical PRODUCT.md present, see the unseeded route below), the rolls still serve you as a non-interactive variety source: on an open world or open layout, run `concept-seed`, weigh the hand as written, take the assigned direction or structure (or a winning challenger), and skip `serve-question`; the choice is recorded as delegated, exactly as an approval is. Where it cannot, choose among your own grounded options instead, with no picker. Showing alternatives is still right when the user asks to see them. Delegation covers design choices only: it implies no approval for destructive writes (replacing DESIGN.md or its sidecar, deleting or overwriting user assets, changing shared tokens outside the task).
- **Unseeded route (no canonical PRODUCT.md, or the seed is unavailable).** `concept-seed` needs the canonical PRODUCT.md file: without it the script exits 1 with `NO_PRODUCT_MD`, however complete the brief or equivalent docs are. When that file is absent, or the seed is unavailable, errors, or depends on telemetry or network access the user declined, every "run `concept-seed`", "rolls", "no substitute, no skip", PRESENTATION, MODE RULES, and SEED REFERENCE instruction in these files is off, at surface and direction scope, for `shape`, and for delegated runs alike. With a canonical PRODUCT.md and a working seed, the normal seeded flows apply unchanged.
  - **Do not force the seed.** No init, no PRODUCT.md or other collateral written to make the script pass, no opt-in request, no retry of the script or the network, and no invented seed, roll, challenger, verdict, or catalog id.
  - **Author the options.** From the approved facts (request, brief, equivalent docs, approved artifacts, code), author three distinct, grounded options: directions via steps 1 to 3 of [new-work-world.md](new-work-world.md), structures via step 3 here. Read the mode's rules from its file ([mode-persuade.md](mode-persuade.md), [mode-operate.md](mode-operate.md), [mode-read.md](mode-read.md)) in place of a MODE RULES block.
  - **Keep the picker visual** where the table calls for a visual selection, the user asked for one, or a board is already open. Prefer the native board, which runs without PRODUCT.md: `impeccable serve-question --schema` for the shape, then `--start --payload <file>` with three cards of `kind: grounded` (no `assigned`, `dealt`, `pick`, `challenger`, or canon card, and no `catalogId`), each carrying a `wireframe`, an `html` sketch, or a `comp` (only where image generation exists and pictures are wanted), plus `steer: true`, `reroll: true`, and `buildPath` (`value: "code"`, `toggle: false` for sketches and wireframes). Collect with `--wait --key <key>`. A `steer` on a card means build that card with that change; on a `reroll` ANSWER, author a fresh hand of three (applying any steer, dropping what was shown) and deliver it with `--update --key <same key> --payload <file>`, never a second `--start`. With no launcher or native board (exit code 2 from starting it, or a harness that cannot hold `--wait`), present the same three as structured visual choices through the structured question tool.
  - **The selected card is binding.** It is the direction or structure to build, recorded in step 5 with `seed: none (unavailable)`; a selected or approved comp is the approved design and owes no further round or re-approval.
  - **Delegated or unattended:** no picker. Choose the strongest grounded option and record the assumptions and the alternates passed over.
  - **`shape`:** the same options and selection, returned to [shape.md](shape.md) as step 5 says.
  - Explicit opt-outs (skip-layouts, no picker, no pictures, no telemetry) and the capture and privacy rules below hold on this route as on every other.
- **Canvas-only MagicPath.** Work from the supplied canvas context with MagicPath's native tools and revision previews. No `context` loader, PRODUCT.md/DESIGN.md, surface brief, dev server, decision page, `build-phase`, or local capture is required; alternatives, when warranted, are canvas variants. A handoff into a repository instead follows that repository's conventions and destination checks (steps 6 and 7 against the destination app).
- **Captures.** Before any screenshot or capture, including ones a tool takes automatically (`first-viewport --capture`, `comp-diff`, a page screenshot used as an image-generation reference), apply the local screenshot rules: only safe synthetic or sanitized surfaces; the smallest scope that answers the check (page, viewport, or element, never the full desktop); temporary captures in ignored local storage outside shared or synced folders (`.impeccable/review/` and `.impeccable/mocks/` qualify only when ignored and unsynced); retain only necessary, authorized, sanitized evidence and delete the rest of your own temporary captures (never the user's files). A reference image passed to an image tool leaves the machine: send only sanitized captures, or carry the look in words instead.

## 1. Decide what is already true

Read the project's design record (DESIGN.md or its equivalent), approved artifacts, representative code, tokens, components, and assets.

- **Redesign:** preserve product truth, content, function, constraints, and explicit brand commitments; replace the old visual world rather than polishing it.
- **Established world:** inherit it. Missing DESIGN.md never erases coherent code identity; work from it (documenting it only when a record is wanted) instead of inventing one.
- **Incomplete brand:** preserve confirmed assets and recognizable traits, then expand the system with the user for this surface.
- **Seeded world:** DESIGN.md's frontmatter names a catalog `world:` (from `impeccable world <id>`) with no code carrying it yet (starter CSS does not count). Treat it as established even when boot reports no visual authority, and never roll or replace it unless the user explicitly asks for a redesign (step 4 of [new-work-world.md](new-work-world.md)). Its prose and colors stay directional until the first build resolves them and `document` records the system. Surface rolls deal structures only for this world, where the world's `Reference image:` line in DESIGN.md is the comps' anchor; on code-led builds download it into `.impeccable/reference/` (never `.impeccable/mocks/`) and open that path before coding.
- **World named in the request:** unless DESIGN.md names it, first run `.agents/skills/impeccable/scripts/impeccable world <id>` (stop on failure; never rerun `context`; while shaping, only read `--print`). If it writes nothing, ask (delegation does not cover this overwrite), then replace DESIGN.md and `.impeccable/design.json` with `--print`'s `design_md` and `sidecar`. Then step 2 and `concept-seed --scope surface` (on step 0's unseeded route, its authored structures instead).
- **No visual authority:** create a new world with the user (or for them, when delegated).

A section, component, feature, or state inside an established surface inherits that surface. Never turn a local addition into a new identity exercise.

## 2. Ask what will change the work

Follow step 0's route. On a genuinely open new product, new brand, or major redesign, or when the user asks to be interviewed, run discovery before implementation: get the user's answer through the structured question tool when available, asking two or three related questions per round and waiting. Everywhere else ask only what is materially unresolved, and nothing at all on fixes, narrow or settled work, approved designs, or delegated runs (decide and record the assumption). The design record settles the visual world, not this surface's purpose or concept; the request and approved artifacts may settle those too. The lists below are what to establish, from context first:

- **Persuade:** who must act, what they should believe, which real proof, content, or assets earn that belief.
- **Operate:** the task, information, important states, frequency, constraints.
- **Read:** the reader's question, source material, structure, wayfinding.
- **Experience:** what leads, how exploration unfolds, which interaction or transition matters.

Across modes, establish what success looks like, what must remain untouched, and what would make a polished result feel wrong, asking only where context leaves a material gap. Never ask for CSS values or canned aesthetic lanes. On a new or replacement world headed for a direction round these are product questions only: propose no look of your own before concept-seed has run (on step 0's unseeded route, before the three grounded options are presented together), because a direction named in a question is the one the answer confirms.

## 3. Choose the right amount of invention

The rounds below are for genuinely open choices or a user who asks to see alternatives. A specific approved design, a pinned direction, or a narrow request goes straight to step 5 with no roll, page, comp, or extra approval; a delegated run uses the rolls without the page (step 0). Every roll below assumes a canonical PRODUCT.md and a working seed; otherwise step 0's unseeded route replaces the roll with three authored grounded options and keeps the rest of the round.

### Extend an existing surface

Inherit its world and composition. Resolve only the new purpose, content, hierarchy, states, interaction, and how the addition joins the surrounding experience. No concept tournament, and no DESIGN.md change unless the user approves a durable system change.

### Create a whole surface inside an established world

Keep the visual system fixed. Derive five to seven materially different structures from the content, task, and user behavior, ordered by resonance. A whole new page, screen, or flow is open unless the person's own words, an approved comp or design, or a project spec fix its layout; the kind of content (a pricing table, a list of dates, a form) never settles it. When the boot printed HOW_WE_BUILD: skip-layouts, the person turned this round off: derive the structure yourself and build it, with no decision page; a delegated or unattended run does the same (the roll below may still deal its structures, minus the page), unless the user asks to see the alternatives. For an open layout with a canonical PRODUCT.md, run (unseeded route: skip the script and present your three strongest structures as `grounded` cards per step 0):

`.agents/skills/impeccable/scripts/impeccable concept-seed --scope surface --mode <mode>`

The script deals three structures. Present them on the decision page as equal-salience cards (dealt lead first, with steer and re-roll controls), each carrying plain-word `label`, `thesis`, `title` (like "Pick a layout for your Subscribe page"), and `kind` (`assigned` on dealt lead, `dealt` on the others, or `challenger` with `catalogId` for a winning challenger; no canon or pick card at surface scope).

- **Comp-led (with image generation):** Follow concept-seed's PRESENTATION block. Declare a `comp` under `.impeccable/mocks/decision/` per card and generate them after serving in reading order under [visualize.md](visualize.md) and MODE RULES. Anchor each comp on a seeded world's `Reference image:` (else an existing page screenshot that passes step 0's capture rules) as a reference image (the harness image tool's input image, or `impeccable generate-image --ref`) with a short prompt in visualize.md's shape.
- **Code-led (or without image generation):** Give each card a first-viewport `html` sketch per PRESENTATION, or fall back to `wireframe` (`impeccable serve-question --schema`). Where pages already built in this world exist, the round is code-led whatever the PRESENTATION block printed, with `buildPath.value` `code`: sketches, never generated comps, unless the person asks for pictures.
- **Locking a card sets the build path:** A locked comp builds comp-led and discharges [visualize.md](visualize.md)'s three-option round; a locked sketch builds code-led matching that composition. Skip the roll for local extensions or narrow, specified requests.

### Create or replace the visual world

Read [new-work-world.md](new-work-world.md), follow it, and return for step 4 once a direction is locked (chosen by the user, or by you when delegated).

### The build path of a decision round

Never ask comp-led versus code-led inside a round; follow concept-seed's PRESENTATION block (on the unseeded route there is none: use the defaults below and step 0's payload), and let a user who wants the other path say so in chat.

- **Defaults:** Operate and Read are always code-led. Persuade and Experience read `buildPath` from `.impeccable/config.local.json` over `.impeccable/config.json`, defaulting to comp-led only when image generation writes full-res rasters to disk (thumbnail/ID-only tools count as unavailable); else state code-led in one line with no toggle. A delegated or unattended run is code-led whatever the default, stated in one line, because the comp-led gates need the user's own approvals ([new-work-comp.md](new-work-comp.md)); it goes comp-led only when the user asked for that path or supplied an approved comp.
- **Payload:** With image generation, pass `buildPath: { "value": <default>, "toggle": true }`; ANSWER returns `buildPath` and `buildPathFlipped`. A flip binds this session only and writes no config. On Persuade/Experience with no recorded `buildPath` when `buildPathFlipped` is true, ask once afterward whether to save it: only the user's explicit yes to saving writes the flipped value to `.impeccable/config.json`. No, "just this once", silence, or a headless, delegated, or unattended run writes nothing. Never ask on Operate, Read, an untouched default, or a delegated or unattended run (take the recorded default); update the config when the user asks in words.
- **Comp-led:** Chosen comp is law, generated before building if missing, audited by the step 7 review; fix rounds there correct the build toward the comp and never reopen or re-approve a comp the user already approved.
- **Code-led:** Chosen HTML sketch sets composition, QUALITY BAR calibrates finish, and ambition lives in FIRST VIEWPORT plus a named signature interaction and motion grammar. Still declare each card's `comp` path as a flip reserve: if `--wait` returns `BUILD PATH FLIPPED`, generate open cards' comps (lead first) and wait again.
- **Fallback:** Structured-tool fallbacks carry no toggle and follow PRESENTATION. Use `followup: true` via `--update` for later rounds over the same table.

## 4. Commit the world

Pick a color strategy before picking colors: Restrained (neutrals tinted from the world plus one accent; common on screens people operate or read, where the mode's rules still ask colour to do real jobs), Committed (one saturated color carries 30-60% of the surface), Full palette (3-4 named roles), or Drenched (the surface IS the color). Persuade and Experience surfaces have permission for the bolder strategies; take them when the brief allows. Color commits at page scale: fields that own whole regions, not accents scattered over a neutral ground. Dark or light is never a default: write one sentence of physical scene (who uses this, where, under what light) and let it force the answer.

Choose faces like objects from the subject's world, in the mode's register. Operate and Read surfaces are well served by system stacks and workhorse UI faces; Persuade and Experience surfaces want faces with a point of view, and these training-data defaults mean you stopped looking: Fraunces, Playfair Display, Cormorant, Lora, Crimson, Newsreader, Syne, Space Grotesk, Space Mono, IBM Plex, Inter-as-display, DM Sans, DM Serif, Outfit, Plus Jakarta Sans, Instrument Sans. Naming one of these faces anyway requires a reason no other face could satisfy, and a subject association is never that reason: books wanting a serif, bookshops wanting hand-lettering, and tech wanting a mono are the associations the list exists to break.

Calibration: AI-generated interfaces cluster around a few looks regardless of subject: warm cream ground, high-contrast serif display, and a terracotta or signal-red accent; near-black with one neon accent and glowing edges; broadsheet-editorial hairlines, italic display serif, and small tracked mono labels; flat saturated ink with black boxes, hard offset shadows, and heavy condensed display type. All are legitimate when the brief calls for them. Where the brief leaves the aesthetic free, landing in one means the self-check failed: if someone could guess your aesthetic from the category alone, or from category-plus-avoidance, rework until neither answer is obvious. Energy is not the enemy of trust: a brief's negative constraints (no gamification, no hype) rule out those devices, not exuberance, and adjectives describing the product's behavior (quiet support, calm coaching) do not dictate the surface's energy. A bookish, warm, or child-facing subject does not soften the calibration: book cloth, thread, jackets, endpapers, and shelf ephemera span the whole saturated spectrum, and cream paper is the smallest corner of that world; landing on cream plus serif for a book subject is the default wearing the subject's clothes. A brief-pinned world pins the world, not its softest rendition: the pinned world's full material range stays in play, and a rendition matching what any model ships for that world failed the self-check at execution rather than selection.

## 5. Record the decision

On a new or replacement world, a direction or structure chosen in a round (by the user or by delegation), or any comp-led build, settle the chosen direction before writing code as a development-only direction contract. Holding the contract is owed; writing it to a file is a separate decision (see "Where the contract lives" below). Extensions, fixes, narrow work, a specific approved design that already states these things, and canvas-only work need no contract or brief: hold the direction in working context. The contract is six short blocks (~150 words; do not count words):

- **THESIS:** The one idea this surface owns and the category default it refuses.
- **OWN-WORLD:** The palette and component language, recognizable with content removed.
- **STORY:** What the visitor understands, believes, and does.
- **FIRST VIEWPORT:** Exact composition, scale, and primary action placement.
- **FORM:** The chosen form, its ordered-list position, and the SEED REFERENCE concept-seed printed (`seed:` and 16 hex), never the raw seed key (on the unseeded route write `seed: none (unavailable)` in place of the reference and name the selected `grounded` card, or the delegated choice, as the binding; or write `seed: none (pinned)` in place of both the list position and the reference, followed by the quoted words or the approved artifact that pin it, when a pinned direction or approved design skipped the roll). A delegated choice adds `chosen: delegated` and its assumptions.
- **FINISH:** In the project's own words, how this build ends. That is one rendered review and its verdict, with any design record the project owes and provenance on every shipping raster where those apply.

If any block reads like a mood, the direction is not decided yet.

Never copy the direction contract into implementation source or any browser-delivered artifact: no HTML or framework comments, hidden DOM, `<template>`, `data-*` attributes, rendered JSX or TSX, serialized props or state, React Server Component payloads, client bundles, metadata or JSON-LD, accessibility-only text, or sibling served files.

On a new or replacement world, the design record is written from the built world at finish (section 7) where the project keeps one or the user wants one; ordinary extensions do not rewrite DESIGN.md.

**Where the contract lives.** When a contract is owed, verify all six blocks and the seed reference (`seed: none (unavailable)` or `seed: none (pinned)` when a direction pinned whole skipped it) are present before building, wherever it is held:

- **Working context (the default).** When no project brief or active native flow needs the contract on disk and the user did not ask for it to be persisted, keep it in working context, write no file, and state it in the final report where choices were delegated.
- **A file, only where authorized.** Write it under `## Direction contract` only to an existing project location that is authorized: the project's own brief by its convention, a location the user asked for, or the native surface brief when an active native flow requires it as state. Create no new brief or collateral otherwise.
- **Writing.** Read before updating, change only the contract section, then read once more to verify. Replacing or overwriting anything else in an existing brief needs the user's say; delegation does not cover it (step 0).
- **Native surface brief.** Use these commands only when that native file is the location in use:
  - `.agents/skills/impeccable/scripts/impeccable surface-brief read <primary-target>`
  - `.agents/skills/impeccable/scripts/impeccable surface-brief write <primary-target> <body-file> [related-target ...]`

Keep a written brief small (scope, mode, audience, job, proof, constraints, direction, open decisions) without duplicating PRODUCT.md or DESIGN.md tokens.

On comp-led builds with any image generation available (native or API fallback), run [visualize.md](visualize.md)'s comp round (three options: chosen decision comp plus two variations) unless a surface roll or the unseeded route's picker locked a comp, an approved comp or design already fixes the composition, or the run is delegated (visualize.md says what each case does instead). Image generation being available never by itself requires comps or another approval. On code-led builds, skip by contract and carry ambition in FIRST VIEWPORT and the named signature interaction.

For `shape`, return the direction to [shape.md](shape.md) and stop before persistence or implementation.

## 6. Build with full commitment

Build the assigned direction, not a safer interpretation of it. The form supplies structure, reading order, component conventions, and native motion; the product supplies every fact. Commit every atom: nav, buttons, inputs, and links are rebuilt in the form's vocabulary, and a stock component inside a committed form is a lapse. Land the first build fully committed; the passes that follow exist to make the committed thing clear and effective, never to dilute it. In unattended work, the safe rendition is the known risk.

### Comp-led: the comp is a measured contract

On a comp-led build, read [new-work-comp.md](new-work-comp.md) before writing the spec or any code, and follow it: the measured contract, the spec, and the build-phase gates live there.

### Both paths

- **The first viewport is a thesis, not a header.** Demonstrate the mechanism immediately, at the scale the form has in life; do not trap the concept inside a standard hero or card shell. The memory test: if someone left after one viewport, what would they describe an hour later? If the honest answer is a mood, the concept has not committed yet.
- **Prove, don't claim.** Show the subject doing its job: the interface at work, the mechanism dramatized, specifics a competitor could not copy-paste. Demonstration data is design material: author it at full fidelity and label it synthetic; claims stay uninventable.
- **Author the assets; never substitute chrome.** Great surfaces live on carefully made content: names, entries, copy, covers, thumbnails, textures. In greenfield work every blank the ask round left open is yours to author at production fidelity; content is authorable, claims are labelable, no section is omittable. Gradients, glass, generic icon tiles, and many-vertex `clip-path` polygons where an authored asset belongs are the gap wearing chrome; the detector flags the last two.
- **Draw a print material in its own technique.** On a code-led build, a world whose illustration is engraved, etched, or pen-and-ink is drawn as line: strokes carry the form, hatching (SVG patterns clipped to each shape) carries the tone, and colour sits inside the lines as a translucent wash. Flat fills under a thin outline read as clip-art, which the step 7 review sends back for a rebuild. Use the world's own assets or one drawn subject per plate; never write a drawing engine.
- **Build the form's web leverage.** When the chosen world names a technique (canvas, WebGL, view transitions, generative motion), build the technique itself, not a static imitation of it.
- **Pace the scroll like a studio.** Vary density, scale, image, motion, and quiet inside one grammar; a dense passage earns a quiet one, and the page ends anchored by a real close. One spacing rhythm throughout, with more space above a heading than below it.
- **Use real, verified imagery when the brief implies it.** Search for the subject's physical object rather than the category; one decisive photo beats five mediocre ones. Verify stock URLs resolve. Plan each raster around its largest planned display, the source region that remains after cropping or sprite slicing, the relevant pixel density and its small-screen crops. A shared thumbnail source, an intentional soft or pixelated effect, an upscaled source that holds at use size and a suitable incumbent asset are all acceptable. The craft floor's imagery check confirms the result at use size in the existing render pass.
- **Author motion as material.** Give the page the form's native motion once, orchestrated, rather than scattered hover effects. Bound expensive effects and keep content visible by default.

Preserve semantics, accessibility, performance, responsiveness, project conventions, and working behavior.

## 7. Inspect and finish

### Capture and self-check

Apply step 0's capture rules first; they bound every command below (if `.impeccable/review/` is not ignored and unsynced, capture to a temporary ignored path instead and pass that path wherever this section names the folder). Canvas-only work inspects the revision preview its tool returns instead of this pass. Where Design Review owns the finish review and already holds current evidence for the changed surface (captured after the last edit, at the sizes that matter), use it: take no duplicate first-viewport captures, and capture only what that evidence lacks. Otherwise inspect target sizes in one capture pass per breakpoint into `.impeccable/review/`:

- **Web:** Run `.agents/skills/impeccable/scripts/impeccable first-viewport <page> --thesis <FIRST VIEWPORT selector> --action <primary action selector> --capture .impeccable/review` (writes `desktop.png` and `mobile.png`; checks fold, gaps, sample labels, dead actions; no custom harness). Pass `--figures-supplied` only if the user supplied them. Add `user-<width>.png` if the harness reports the user's width.
- **Native:** Capture shipped device classes per OS (`phone.png`, `tablet.png`, suffixed per OS on adaptive) per the platform reference.
- **Interactive surfaces:** Drive the states this work built or changed (open, closed, hover, focus, error, empty, overlong, as they apply) for overlap and clipping; states unrelated to the change are out of scope; on WebKit/iPhone where Tab skips links and Option-Tab draws a native ring, press Tab once then focus via `page.evaluate`.

Validate captures before sending: every capture is newer than the last edit (recapture over this pass's own files by name; never clear the folder or delete files this pass did not write), settle motion, shoot the page (never the desktop) full-page from the top where the check needs the whole surface, match comp dimensions, and open every image to catch blank, wrong, or half-loaded regions (invalid captures force `disposition: recapture`).

Walk the direction contract (or the request and approved design, where no contract was owed) over captures: every STORY action works, code-drawn subjects read at shipped size, and Persuade surfaces explain what, why, and the primary action in seconds. On comp-led builds, run `.agents/skills/impeccable/scripts/impeccable comp-diff --comp <approved comp> --build .impeccable/review/desktop.png (or Design Review's current desktop capture) --spec .impeccable/build/spec.json --out-dir .impeccable/review/diff/final` and fix missing/contradicted regions. Batch material fixes and confirm once; open build-phase gates stay open until passed.

### Finish review handoff

Stop in-thread defect hunts after confirming. On hookless web builds, run `.agents/skills/impeccable/scripts/impeccable detect --json` once on changed targets, fix mechanical issues, and pass remaining findings to the reviewer; native skips the detector and notes so in the packet.

Exactly one rendered review closes the build; pick its owner once and never stack a second:

- **Coordinated workflow (the default whenever `design-review` is installed or an orchestrator routes this work):** `design-review` owns one scoped rendered QA. Hand it the same packet listed below, scoped to the changed surface, reusing current captures (its own or this section's) rather than recapturing. Do not spawn the finish reviewer or run the degraded reviewer alongside it. Share its evidence and findings with `ui-ux-scorecard` when a scorecard applies. Follow its outcome in its own terms: batch the material fixes once, and confirm only the affected checks once with design-review's evidence; report what stays unresolved and any verification limits. The native disposition words, Verdict Pass, and extra review cycles below do not apply on this route.
- **Standalone (no design-review in the workflow), or the user explicitly asks for an independent critique:** the native finish reviewer, as the next paragraph describes. Its spawn needs delegation to be authorized in this session; otherwise run the degraded reviewer inline. Its packet carries only captures that pass step 0's rules.

Native finish reviewer (standalone route only): spawn `impeccable-finish-reviewer` (`impeccable_finish_reviewer` in Codex; `/impeccable-finish-reviewer` in Grok Build; Copilot: "Use the impeccable-finish-reviewer agent") fresh with no forked history (`fork_turns: 0` in Codex); reload this file after compaction (parent always captures). Never read agent definitions first; wait with one long timeout and respawn once on empty/thrashed returns. Pass request, confirmed answers or recorded delegated assumptions, artifact path, `.impeccable/review/` captures, direction contract (or the approved design that stood in for it), hook/detector findings, QUALITY BAR and approved comp paths (or chosen decision comp on code-led builds), comp-led `.impeccable/build/state.json`, spec, `.impeccable/review/diff/hero/` and `final/`, `craft-floor.md`, build path and image-gen status, and on native `[ios.md](ios.md)`, `[android.md](android.md)`, or both plus "no detector ran". Only harnesses without subagents run [degraded/finish-reviewer.md](degraded/finish-reviewer.md) inline after leaving build context, disclosed in one line.

Standalone route only: act on the native reviewer's disposition word (one of four):

- **recapture:** Evidence failed; recapture cleanly for a fresh full review, never a verdict pass.
- **rebuild:** Fidelity failed wholesale; re-derive named regions/assets and send recaptures for a fresh review. Inform the user; consult only on a second rebuild or discarding approved content.
- **ship:** Report the verdict at scope and proceed to docs.
- **fix:** Batch material fixes strictly from reviewer findings (never run a second detector), rebuild once, and recapture the same files (comp-led: rerun `.agents/skills/impeccable/scripts/impeccable build-phase advance` while a phase stays open); verify each visual fix by recapturing and re-measuring that exact region. Send recaptures to the same reviewer for a Verdict Pass (or [degraded/finish-reviewer.md](degraded/finish-reviewer.md)). Unattended runs get one round (final verdict, open findings reported); attended runs may take a second if fixes stay partial, then let the user choose between shipping and another round. Stop when a round resolves nothing.

Rasters created or replaced in a rebuild/fix round keep [visualize.md](visualize.md)'s provenance rules. Unreference abandoned rasters in the same batch and delete only those this build itself generated; user-supplied or pre-existing assets and rasters are never deleted or overwritten without the user's say (list them in the close instead). Before sending recaptures, run `.agents/skills/impeccable/scripts/impeccable embed-prompt --scan <asset-dir...>` across shipping raster dirs and embed missing prompts or origins without deleting flagged files.

Report the final verdict at scope without softening open findings: under the native reviewer's disposition word on the standalone route (never calling a Verdict Pass whole-surface approval), in design-review's own terms on the coordinated route. When the user challenges a passing verdict with evidence, return it to the same owner for a fresh review rather than patching inline.

### Documentation and close

A design record is owed only on a new or replacement world, a seeded world's first build, or an approved system change, and only where the project keeps DESIGN.md (or the user asks for one): the rest of this paragraph applies there. Where the project records design decisions elsewhere, update that artifact by its own conventions instead; where nothing is owed (extensions, fixes, approved-design builds, canvas-only work, a project with no design record that did not ask for one), skip the documenter, report durable decisions in the close, and finish on the review alone. After the last correction, if DESIGN.md exists at the write boundary on a new/replacement world or approved system change, show it first; a delegated or unattended run does not ask and does not overwrite or merge on its own authority: it leaves the existing record untouched, reports the proposed record or changes in the close, and names the record as pending the user's choice. Ask with Codex's structured user-input/question tool when available, or directly in chat if it is not, and wait for the answer before continuing. Offer refresh, overwrite, or merge (seeded worlds' first builds auto-refresh, keeping `world:` and sidecar `seededFrom`). Then spawn the shipped documenter, `impeccable-documenter` (`impeccable_documenter` in Codex), in parallel with the post-correction verdict/review (respawning after any later batch once the prior run returns), passing project root, artifact path, direction contract, PRODUCT.md or the equivalent product context, [document.md](document.md), write boundary, and that choice. Without subagents or delegation authority, load [degraded/documenter.md](degraded/documenter.md) and [document.md](document.md). Where the record is owed, new, replacement, seeded worlds, and approved system changes write token-bearing DESIGN.md and `.impeccable/design.json`; extensions check against the incumbent system, preserve files, report evidence, and leave pre-existing drift alone. Finish only when the review and any owed record are both complete, or the record is reported as pending the user's choice.

On comp-led builds, run `.agents/skills/impeccable/scripts/impeccable build-phase finish --disposition <ship|fix|rebuild|recapture>` before closing; any edit after the last captured gate requires rerunning `finish --disposition ship`. On the coordinated route the word only closes build-phase bookkeeping (`ship` when design-review leaves no material finding open, else `fix`) and starts no native review cycle. Never record `fix` over an open gate; follow its route or report it open.

Open the final response with one line stating the page is ready and how to open it (URL, serve command, or path), or what remains, then the verdict at scope, then any delegated choices and their assumptions. Report findings only on shipping files, never `.impeccable/`.
