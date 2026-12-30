<!-- Modified from pbakaus/impeccable 4.13.16 (Apache-2.0). See PROVENANCE.md for the changes. -->

# Init flow

`init` captures durable product truth in PRODUCT.md. It never invents a visual world or writes DESIGN.md ([new-work.md](new-work.md) creates or expands one; [document.md](document.md) records an incumbent one). Runnable web projects may also receive `.impeccable/live/config.json`.

## Step 1: Load current state

SKILL.md's Local policy governs this flow. Run init when the user asks for it, or when durable product context is materially missing for genuinely open work; a missing PRODUCT.md alone is neither a reason to run it nor a gate on other work.

Use the PRODUCT.md path resolved by `impeccable context`, or the project's equivalent product document, rather than creating a competing authority. In a monorepo child app inheriting root context, confirm shared versus app-specific scope before writing.

- **No PRODUCT.md:** reuse equivalent product documentation and approved context. Explore, close material gaps, and write PRODUCT.md when the user asked for init or agrees a record is useful; otherwise resume with the context in hand.
- **PRODUCT.md exists:** update only material stale or missing facts relevant to the request; do not reopen confirmed fields.
- **Legacy PRODUCT.md:** add only durable missing facts; absent `## Platform` means `web` unless evidence says otherwise.
- **Only DESIGN.md exists:** leave DESIGN.md untouched and use it as context; add PRODUCT.md under the same rule as above.
- **Redesign/rebrand:** preserve confirmed product truth unless the user changes it; visual replacement belongs to new-work.

Never silently overwrite an existing file or offer DESIGN.md during init. If another command invoked init, resolve only the material context gaps and resume it (`shape` resumes its task discovery first; visual builds continue in new-work).

## Step 2: Explore the project

Scan the repo first so the user never repeats known facts: product docs and copy, package/config and app boundaries, features/workflows/routes/roles, existing brand assets and commitments, platform/accessibility signals, and dev command/entry if live mode applies. Treat repository evidence as a hypothesis, not approval, and note visual maturity without documenting or extending the design system.

Form a platform hypothesis: `web`, `ios`, `android`, or `adaptive` (one product adapting its design language per OS). Mobile web and web-wrapped native shells remain `web`.

## Step 3: Interview for product truth

Ask only about material gaps that the repository, existing artifacts, and request do not answer with strong evidence; the existence of a question tool or of this step does not create a need to ask. With no material gap, skip the interview and state the reading you are recording.

When a gap is material, ask with Codex's structured user-input/question tool when available, or directly in chat if it is not, and wait for the answer. Group two or three related questions per round (one if there is a single gap), never repeat a settled or already-asked question, and add a round only when an answer exposes a new material gap. For an explicitly requested init on a new product, confirm the inferred record once before writing a new PRODUCT.md; a user who asks for a fuller interview gets one.

When the user delegated the decisions, the run is autonomous, or no answer mechanism is available (or a probe errors or times out), infer from the brief and repository, label every inferred fact in the record, and disclose the assumptions early in your reply rather than blocking.

Candidate questions, highest impact first (ask only the unanswered ones):
1. Who is the primary user, in what situation, and what job are they doing?
2. What does the product make possible, and what is its meaningfully different mechanism or position?
3. What durable constraints, assets, evidence, or product facts must future work preserve?

Confirm a genuinely ambiguous platform separately. On a greenfield build with no framework or scaffold, treat stack as a user decision unless it is already stated or delegated: propose a plain default once (web: static HTML/CSS, "I'll build a simple site you can host anywhere, unless you already use something like Squarespace or Shopify"; native: the platform's toolkit), asking stack and host outright only when the user signals technical preferences. Record their answer under `## Stack`, or `"delegated: <what you chose and why>"` when they accept your choice. Add another round only for material audience, brand commitment, evidence, or accessibility gaps, and record undecided facts rather than inventing them.

Do not ask for aesthetic direction, feel, visual references, colors, typography, or style during init; if volunteered as a binding constraint, record it without expanding it.

**Belongs here:** users, jobs, workflows, purpose, success, positioning, operating context, capabilities, constraints, terminology, evidence, platform, accessibility, confirmed voice, assets, and brand commitments.
**Does not belong here:** visual worlds, palettes, typography, components, page concepts, visitor mode, narrative/CTA strategy, or invented testimonials, pricing, benchmarks, or deployment claims.

## Step 4: Write PRODUCT.md

Write only confirmed facts and explicitly marked open decisions; omit irrelevant sections instead of adding filler.

```markdown
# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
[Greenfield only: user's answer, e.g. "static HTML/CSS", "Astro", or "delegated: <choice and why>". Omit on existing codebases.]

## Users
[Primary users, situation, and job. Add secondary audiences only if confirmed.]

## Product Purpose
[What the product does, why it exists, and what success means.]

## Positioning
[Mechanism or claim a neighboring product could not truthfully copy.]

## Operating Context
[Workflows, environments, tools, documents, materials, and rituals used with or evaluating the product.]

## Capabilities and Constraints
[Confirmed functionality, technical constraints, terminology, and explicitly undecided facts.]

## Brand Commitments
[Existing name, voice, assets, personality, identity constraints, and binding references. Omit if none.]

## Evidence on Hand
[Real content, data, demos, testimonials, case studies, press, or assets with paths. State absences not to fabricate.]

## Product Principles
[Three to five durable strategic principles from confirmed answers; no visual recipes.]

## Accessibility & Inclusion
[Known user needs or required standard. Omit if none established.]
```

`## Platform` is the bare value `web`, `ios`, `android`, or `adaptive`. Preserve useful legacy headings and follow repository artifact conventions. Write new files at `PROJECT_ROOT/PRODUCT.md` (or update the resolved path or the equivalent project document) before any visual-world work that depends on the record. Copy `<!-- impeccable:product-schema 1 -->` verbatim on writes and updates (only bump it when this template changes it); if boot flags retired sections as deprecated, delete them once the user agrees.

When the recorded platform is `ios`, `android`, or `adaptive`, load [ios.md](ios.md), [android.md](android.md), or both before any design work (`impeccable context` could not know the platform before PRODUCT.md existed).

### Completion gate

When init set out to write PRODUCT.md, verify it exists at the resolved path with the confirmed (or labeled-inferred) record before loading new-work or resuming shape/build, and never pass off interview notes, planning packets, or design prose as that record. When init was only closing context gaps, the gate is that material product context is available in the request, existing artifacts, or equivalent project documentation; a particular filename is not required.

## Step 5: Record workflow defaults

When image generation is available (a harness-native image tool or `IMAGE_GEN_AVAILABLE` from `impeccable context`; silent boot does not rule out harness-native tools) no `buildPath` is recorded yet, and a genuinely open landing or showcase build is in scope with a user available to choose (skip the question for delegated or autonomous runs, fixed or approved designs, narrow work, and canvas-only MagicPath), ask once as its **own separate question** (never inside the stack round) how new **landing pages and showcase surfaces** should start (app screens and documents are always code-first). State the tradeoff plainly: **comp-first** (an image sets the bar before code; bolder composition, slower, build must match the image) or **code-first** (build directly from the direction contract and audit at finish; leaner, faster).

Merge only the user's explicit answer (`"buildPath": "comp"` or `"buildPath": "code"`) into `.impeccable/config.json`. Never write `buildPath` into PRODUCT.md or `## Stack`, and never store an unanswered recommendation. If unanswered or not asked, record nothing and, when a build follows, state in one line which path this session is using (`comp-first` on landing/showcase when image gen exists, `code-first` on app/document) and that it is not saved; unset is a valid state (the decision page toggle overrides a single session, and new-work's one-time offer saves on first flip). Honor any existing `buildPath` in `.impeccable/config.json` or `.impeccable/config.local.json` silently. Without image generation, code-first is the only path.

Configure live mode only when the user wants live iteration: skip native or non-runnable projects, leave existing config untouched, otherwise follow [live.md](live.md) (CSP edits still require consent).

## Step 6: Wrap up or resume

Summarize captured, inferred, and undecided facts without offering DESIGN.md merely because it is missing. When this run created Impeccable files, tell the user once which of those that exist are meant to be committed: PRODUCT.md, DESIGN.md, `.impeccable/config.json`, `.impeccable/surfaces/`, `.impeccable/design.json`, `.impeccable/live/config.json`, and `.impeccable/critique/ignore.md` (avoid a blanket `.impeccable/` gitignore; runtime dirs ignore themselves and `.impeccable/config.local.json` stays local).

When init was the request itself, recommend one next step from actual state (when another command invoked it, just resume):
- Empty/early project: ask for the first surface to build, or `$impeccable shape <surface>` for a brief without code.
- Coherent existing UI without DESIGN.md: `$impeccable document` if they want the incumbent system recorded.
- Existing surface needing work: name the best scoped command.
- Runnable web project ready for iteration: `$impeccable live`.

If another command invoked init, resume without rerunning `impeccable context`.
