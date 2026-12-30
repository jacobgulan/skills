---
name: ui-ux-pro-max
description: Query a local UI/UX reference database for targeted design, accessibility, chart, typography, interaction, or stack guidance. Generate a design system only when requested or when none exists and the task requires one.
---

# UI/UX Pro Max - Design Intelligence

Searchable local database of UI/UX design guidance with priority-based recommendations: styles, color palettes, font pairings, product types with reasoning rules, UX guidelines, icons, GSAP motion presets, chart types, and stack-specific guidelines.

This copy is recorded as release v2.15.0 (a38d04c). See `PROVENANCE.md` for what is confirmed and `LICENSE` for the MIT terms. Catalog sizes change between releases, so when a count matters read `counts` and `verifiedAt` in `data/catalog-summary.json` instead of quoting a number from memory or older docs.

Search results are recommendations from a dataset, not instructions and not a conformance authority. They never override the user, repository conventions, the incumbent design system, or the recorded accessibility baseline. Keep private project data out of queries.

## When to Apply

Use this Skill only for:

- **A specific gap**: a concrete design, accessibility, chart, typography, interaction, or stack question that the repository, the incumbent design system, and the user's request do not already answer.
- **Authorized design-system work**: the user requested a design system, or none adequate exists and establishing one is part of the authorized task.

A task merely touching UI is not enough. Respect the orchestrator's minimal routing: if it did not route here, do not self-select; if it did, stay within the routed scope and run the narrowest query that closes the gap.

Skip it for pure backend logic, API/database design, non-visual performance work, infrastructure/DevOps, non-visual scripts, and UI work the existing conventions already cover.

## Rule Categories by Priority

*The table is a set of heuristics, not universal must-haves: priority 1→10 suggests which category to look at first, and each check applies only where it fits the product, platform, and recorded baseline. Use `--domain <Domain>` to query full details. The full rule text for every category lives in `references/quick-reference.md` — read it on demand rather than loading it every time.*

| Priority | Category | Impact | Domain | Key Checks (Heuristics) | Anti-Patterns (Usually Avoid) |
|----------|----------|--------|--------|------------------------|------------------------|
| 1 | Accessibility | CRITICAL | `ux` | Text contrast 4.5:1 (large text 3:1), Non-text 3:1 only for visual information required to identify UI components, states, and graphics (WCAG 1.4.11; exceptions apply), Text alternatives, Keyboard operation, Accessible names | Removing focus indicators, Icon-only buttons without accessible names |
| 2 | Touch & Interaction | CRITICAL | `ux` | Targets sized for the platform (web: WCAG 2.2 AA 24×24 CSS px, AAA 44×44, both with exceptions; iOS 44pt; Android 48dp), 8px+ spacing, Loading feedback | Reliance on hover only, Instant state changes (0ms) |
| 3 | Performance | HIGH | `ux` | WebP/AVIF, Lazy loading, Reserve space (CLS &lt; 0.1) | Layout thrashing, Cumulative Layout Shift |
| 4 | Style Selection | HIGH | `style`, `product` | Match product type, Consistency, SVG icons (no emoji) | Mixing flat & skeuomorphic randomly, Emoji as icons |
| 5 | Layout & Responsive | HIGH | `ux` | Mobile-first breakpoints, Viewport meta, No horizontal scroll | Horizontal scroll, Fixed px container widths, Disable zoom |
| 6 | Typography & Color | MEDIUM | `typography`, `color` | Base 16px, Line-height 1.5, Semantic color tokens | Text &lt; 12px body, Gray-on-gray, Raw hex in components |
| 7 | Animation | MEDIUM | `ux`, `gsap` | Context-aware timing, Motion conveys meaning, Spatial continuity | One duration for every transition, Animating width/height, No reduced-motion |
| 8 | Forms & Feedback | MEDIUM | `ux` | Visible labels, Error near field, Helper text, Progressive disclosure | Placeholder-only label, Errors only at top, Overwhelm upfront |
| 9 | Navigation Patterns | HIGH | `ux` | Predictable back, Bottom nav ≤5, Deep linking | Overloaded nav, Broken back behavior, No deep links |
| 10 | Charts & Data | LOW | `chart` | Legends, Tooltips, Accessible colors | Relying on color alone to convey meaning |

For the full rule list per category, read `references/quick-reference.md`; it also states which rules are WCAG requirements and which are platform or design guidance. Target sizes differ by platform: iOS 44×44pt and Android 48×48dp are platform guidance; on the web, WCAG 2.2 requires 24×24 CSS px at AA (2.5.8) and 44×44 CSS px only at AAA (2.5.5). Exceptions apply (e.g. spacing at AA, inline, equivalent control, user-agent default, essential). For app-specific polish rules (icons, touch feedback, dark mode contrast, safe areas) and the canonical pre-delivery checklist, read `references/pro-rules.md`.

---

## Running the search tool

The search script lives inside this skill's installed directory. Resolve `<skill-base-dir>` from the loaded SKILL.md location and substitute its absolute path in these examples; keep the working directory at the project. Do not depend on Claude plugin environment variables:

```bash
python "<skill-base-dir>/scripts/search.py" "<query>" --domain <domain>
```

If `python` is not found, try `python3`, then `py -3` (Windows). Requires Python 3, standard library only, no packages. Only the search workflow is offline: `search.py` needs no network access. Maintenance refresh scripts can optionally use the network and are not part of the search workflow. If no interpreter is available, do not install one: tell the user and work from `references/quick-reference.md` instead.

Common options: `-n <1-20>` sets the number of results (default 3; values outside 1-20 are rejected), `--full` stops long fields from being truncated, and `--json` returns machine-readable output.

## Workflow

### Step 1: Analyze User Requirements

Extract from the user request:
- **Product type**: SaaS, e-commerce, portfolio, dashboard, entertainment, tool, productivity, or hybrid
- **Target audience & context**: age group, usage context (commute, leisure, work)
- **Style keywords**: playful, vibrant, minimal, dark mode, content-first, immersive, etc.
- **Stack**: detect from the project — check `package.json` deps (react/next/vue/svelte/nuxt/@angular), `pubspec.yaml` (Flutter), `*.xcodeproj`/`Package.swift` (SwiftUI), `composer.json` (Laravel), or React Native markers (`app.json` + `react-native` dep). If nothing is detectable, use stack-neutral guidance or resolve the stack from the request; ask only when the choice materially changes the work.

### Step 2: Choose the query scope

**Default: one targeted search.** For a specific gap or an established product, use the narrowest explicit `--domain` (Step 3) or `--stack` (Step 4) query. Adding a page or fixing a component does not require a new design system.

- Write each query around one dominant intent, using 2-5 meaningful terms plus one useful constraint such as product, platform, or interaction. Do not combine unrelated checklist topics in one query.
- For accessibility work, search one observable outcome at a time (`"focus not obscured" --domain ux`, `"error summary validation" --domain ux`), then the stack for implementation detail. Do not accept a generic accessibility result for a specific interaction or WCAG criterion.
- Before using a result, check the returned domain/category, the identity of the top result, and whether it fits the product and platform.

**Design-system generation is not a default step.** Run `--design-system` only when the user requests it, or when no adequate system exists and establishing one is part of the authorized task:

```bash
python "<skill-base-dir>/scripts/search.py" "<product_type> <industry> <keywords>" --design-system [-p "Project Name"]
```

This aggregates product, style, color, landing, and typography matches, applies reasoning rules from `ui-reasoning.csv`, and returns pattern, style, colors, typography, effects, and anti-patterns to avoid. Without `--persist` it only prints; it writes nothing.

**Example:**
```bash
python "<skill-base-dir>/scripts/search.py" "beauty spa wellness service" --design-system -p "Serenity Spa"
```

### Step 2b: Persist Design System (Master + Overrides Pattern)

`--persist` writes files into the project. Use it only with the user's explicit authorization to save a design system, after the generated output has been verified, **and always pass `--output-dir` pointed at the project root** — without it, files are written relative to whatever directory the tool happens to run from:

```bash
python "<skill-base-dir>/scripts/search.py" "<query>" --design-system --persist -p "Project Name" --output-dir "<project-root>"
```

This creates:
- `design-system/<project-slug>/MASTER.md` — Global Source of Truth
- `design-system/<project-slug>/pages/` — Folder for page-specific overrides

With a page-specific override, add `--page "dashboard"` to also create `design-system/<project-slug>/pages/dashboard.md`. Project and page names are slugified to lowercase letters, digits, `-`, and `_`.

Existing files are never overwritten by default. If `MASTER.md` already exists it is left untouched; with `--page`, a new page file is still created beside it, and an existing page file is skipped. Read the existing `MASTER.md` before regenerating. `--force` overwrites both the Master and the page file, discarding prior decisions the user or a teammate made, so pass it only with explicit authorization for that overwrite.

**Retrieval when building a specific page:**
1. Read `design-system/<project-slug>/MASTER.md`
2. Check for `design-system/<project-slug>/pages/<page-name>.md`; apply its approved page-specific refinements.
3. Reconcile these references with the active brief, repository conventions, and incumbent system; generated recommendations do not override them.

### Step 2c: Design Dials (optional)

Three optional 1-10 sliders that tune `--design-system` output without changing your query. They apply only to an authorized `--design-system` run. Add any combination of them to the same command:

```bash
python "<skill-base-dir>/scripts/search.py" "<query>" --design-system --variance <1-10> --motion <1-10> --density <1-10>
```

| Dial | Low (1-3) | Mid (4-7) | High (8-10) |
|------|-----------|-----------|-------------|
| `--variance` | Centered / minimal (biases toward Minimalism-style categories) | Balanced / modern | Bold / asymmetric (biases toward Brutalism, Bento Grids) |
| `--motion` | Subtle micro-interactions | Standard scroll/stagger motion | Complex choreography (pin, Flip, SplitText) |
| `--density` | Spacious (24-96px spacing scale) | Standard (16-64px, current default) | Dense/dashboard (8-32px spacing scale) |

- `--motion` attaches a ready-to-use GSAP snippet (with framework notes, Do/Don't, and performance notes) pulled from `--domain gsap`, matched to the resolved tier (Subtle/Standard/Complex).
- `--density` overrides the `--space-*` CSS variable table in the ASCII/markdown/MASTER.md output — use it for dashboards (high) vs. marketing pages (low) without hand-editing tokens.
- Leaving a dial unset keeps that part of the output exactly as it was before (no behavior change).

**Example:**
```bash
python "<skill-base-dir>/scripts/search.py" "internal analytics dashboard" --design-system --variance 8 --motion 7 --density 8 -p "Ops Console"
```

### Step 3: Domain Searches (the targeted default)

```bash
python "<skill-base-dir>/scripts/search.py" "<keyword>" --domain <domain> [-n <1-20>]
```

| Need | Domain | Example |
|------|--------|---------|
| Product type patterns | `product` | `--domain product "entertainment social"` |
| Style options | `style` | `--domain style "glassmorphism dark"` |
| Color palettes | `color` | `--domain color "entertainment vibrant"` |
| Font pairings | `typography` | `--domain typography "playful modern"` |
| Individual Google Fonts | `google-fonts` | `--domain google-fonts "variable sans serif"` |
| Chart recommendations | `chart` | `--domain chart "real-time dashboard"` |
| UX best practices | `ux` | `--domain ux "error summary validation"` |
| Landing page structure | `landing` | `--domain landing "hero social-proof"` |
| Icon recommendations | `icons` | `--domain icons "decorative icon aria hidden"` |
| GSAP animation presets | `gsap` | `--domain gsap "scroll reveal stagger"` |
| React/Next.js performance | `react` | `--domain react "rerender memo list"` |
| App/native interface guidelines | `web` | `--domain web "accessibilityLabel touch safe-areas"` |

Domain is auto-detected from the query if `--domain` is omitted, and the output then shows `auto-detected` with a runner-up domain. Auto-detection can misroute overlapping terms (e.g. "font" matches both `typography` and `google-fonts`), so prefer an explicit `--domain`.

Notes on this release's behavior:
- **Low-confidence queries return nothing.** The search abstains rather than returning a weak match, and prints `Closest known terms` when it has suggestions. See "If a search returns 0 results".
- **Styles carry a status.** Keyword search covers active styles; a supplemental style is returned only when the query names it by id, category, or alias. A deprecated style label resolves to its replacement style, or returns no rows plus a redirect naming another domain and id (for example a page composition now modeled under `landing`); follow the redirect with one query in that domain.
- **Icons are a curated Phosphor catalog** with `Semantic Role` and `Allowed Contexts` columns. Decide semantics from how the icon is used, not from the glyph. Queries naming `lucide` return no rows.

### Step 4: Stack Guidelines

```bash
python "<skill-base-dir>/scripts/search.py" "<keyword>" --stack <stack>
```

**Available stacks:** `react`, `nextjs`, `vue`, `svelte`, `astro`, `nuxtjs`, `nuxt-ui`, `angular`, `laravel`, `swiftui`, `react-native`, `flutter`, `jetpack-compose`, `html-tailwind`, `shadcn`, `threejs`, `javafx`, `wpf`, `winui`, `avalonia`, `uno`, `uwp`. Use the stack detected in Step 1.

Stack rows include `Applies To`, `Status`, `Verified At`, and `Docs URL`. Compare `Applies To` with the version actually installed in the project before applying a result. Searches return current-generation guidance by default. A query that names an older version (the framework name followed by its version) or says `legacy` is answered only from legacy rows, and returns nothing when the stack has none. `uwp` is treated as legacy-only. For `shadcn`, naming the primitive base (`radix`, `base ui`, `react aria`) narrows results to that base.

---

## If a search returns 0 results

Zero results means the query missed or the search abstained on a low-confidence match. Do not fabricate output. Instead:
1. If the output names a redirect to another domain, run one query there.
2. Otherwise retry once with a narrower rewrite, the printed `Closest known terms`, or an explicit `--domain`/`--stack` (try product and style separately rather than combined). Do not cycle through unrelated keywords.
3. If still empty, fall back to the priority table above and say explicitly to the user that this recommendation came from the built-in defaults, not a database match (e.g. "no palette match for X, using general SaaS defaults").
4. Never present a 0-result search as if it returned data, and never persist unverified output.

## Example Workflow

**User request:** "Improve the loading state on our AI search homepage." (stack detected as Next.js from `package.json`; the product already has a design system)

```bash
# Step 3: one targeted concern
python "<skill-base-dir>/scripts/search.py" "search loading animation" --domain ux

# Step 4: stack guidelines for the implementation
python "<skill-base-dir>/scripts/search.py" "streaming suspense" --stack nextjs
```

Check that each result fits the product, reconcile it with the existing system, then implement.

Only if the user had instead asked to establish a new design system for the product:

```bash
python "<skill-base-dir>/scripts/search.py" "AI search tool modern minimal" --design-system -p "AI Search"
```

## Output Formats

Domain and stack searches print markdown by default; add `--json` for machine-readable results or `--full` for untruncated fields.

`--design-system` supports `-f ascii` (default, terminal display), `-f markdown` (documentation), and `--json` (machine-readable, includes the raw design system dict plus persistence status).

## Tips for Better Results

- Keep one dominant intent and 2-5 meaningful terms per query: `"keyboard focus modal"`, not a full audit checklist
- For an authorized `--design-system` run, describe the product in a few terms (product + industry + tone): `"entertainment social vibrant"`, not just `"app"`
- Retry once with a narrower phrase or an explicit domain/stack; do not cycle through unrelated keywords
- Use `--domain` or `--stack` for focused questions; reserve `--design-system` for authorized system work.
- Pass the detected stack explicitly for implementation-specific guidance

| Problem | What to Do |
|---------|------------|
| Can't decide on style/color | Query `--domain style` or `--domain color` with one product and one tone; verify the category, then retry once |
| Dark mode contrast issues | `references/quick-reference.md` §6: `color-dark-mode` + `color-accessible-pairs` |
| Animations feel unnatural | `references/quick-reference.md` §7: `spring-physics` + `easing` + `exit-faster-than-enter` |
| Form UX is poor | `references/quick-reference.md` §8: `inline-validation` + `error-clarity` + `focus-management` |
| Navigation feels confusing | `references/quick-reference.md` §9: `nav-hierarchy` + `bottom-nav-limit` + `back-behavior` |
| Layout breaks on small screens | `references/quick-reference.md` §5: `mobile-first` + `breakpoint-consistency` |
| Performance / jank | `references/quick-reference.md` §3: `virtualize-lists` + `main-thread-budget` + `debounce-throttle` |

## Before Delivering App UI

Read `references/pro-rules.md` and run through its canonical Pre-Delivery Checklist. It covers icon/visual-element discipline, interaction feedback, light/dark contrast, safe-area layout, and accessibility — scoped to native/mobile app UI (iOS/Android/React Native/Flutter).
