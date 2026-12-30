---
name: design-review
description: Run a structured design critique against the brief and codebase. Checks visual hierarchy, consistency, responsiveness, accessibility, and aesthetic fidelity. Use when the user wants a design review, critique, visual QA pass, or polish pass on built UI. Not for code-only review or standalone scoring.
---

> **Modified adaptation.** This file has been changed from the upstream `design-review` skill in [julianoczkowski/designer-skills](https://github.com/julianoczkowski/designer-skills). The comparison reference is revision `c259656c76d9758d7ead46b0d2f125cbe84f8665`. Licensed under Apache 2.0, see [LICENSE](LICENSE).

This skill runs a structured design review of what has been built, measured against the project's intended experience and established design system. Use a named aesthetic philosophy only when the project chose one.

## Orchestrator and Scorecard Handoff

When invoked by `frontend-design-orchestrator` or alongside `ui-ux-scorecard`, inherit the declared scope, acceptance criteria, accessibility baseline, artifact conventions and current evidence. Existing captures satisfy visual inspection when they identify the implementation and relevant states and still describe the result. Collect only missing or affected evidence; do not restart an otherwise completed review or require a new brief/artifact hierarchy. Apply the checklist to the scoped changes and plausible regressions, not unrelated product surfaces. Share findings and captures with the scorecard rather than run a second visual audit.

Generic checklist advice is a design prompt, not automatically a requirement. Evaluate imported findings against project intent and the exact applicable standard before marking them must-fix. Keep untested behavior explicit; visual inspection alone cannot establish accessibility conformance or user success.

> **CRITICAL — Visual Screenshot Capture**
>
> Every rendered review needs current visual evidence of the implementation, including revision-specific MagicPath previews where applicable. Reuse valid captures from the current workflow, or capture only the missing views once the surface is safe to capture (see Capture Privacy and Scope). Code review alone is insufficient. A screenshot-only request can receive a partial visual critique, with interaction and other unverified claims left open. This requirement is about inspecting evidence, not about saving it: it never requires retaining a capture.

## Capture Privacy and Scope

Apply applicable screenshot and sensitive-output instructions before using any capture tool, including tools that emit an image automatically. Use a safe task surface and synthetic or sanitized data, including for authentication UI tests. Never capture credentials, recovery codes, password-manager contents, or live credential-entry dialogs. Exclude unrelated private content. If safe visual evidence cannot be obtained, give the supported partial review and state the unverified scope; the screenshot requirement does not authorize exposing sensitive content.

Choose the smallest capture that answers the visual question: component, viewport, then full page only when the review needs the entire page and all of it is safe. Reuse valid captures; a screenshot of an unchanged state adds no proof. Make the surface safe before capturing, so images are already sanitized when they reach the model or any destination. Redacting an already-returned image cannot undo its initial disclosure.

Keep temporary captures in ignored local task storage, outside tracked repository files and outside shared or synced destinations. Retain only necessary sanitized evidence, and only at a destination that is authorized (a repository screenshot folder or shared report qualifies only then). Check generated images, logs, and traces before retaining or sharing them. This review process covers the product UI under review, not routine CI polling or deployment confirmation pages.

## MagicPath Canvas Review

For a MagicPath target, follow the host-provided MagicPath skill and the orchestrator's [MagicPath routing](../frontend-design-orchestrator/references/magicpath-routing.md). Use read-only code context for the selected revision and inspect its native `view_component` image. Preserve a referenced revision; after an authorized edit, use the returned resulting revision. Do not start a code session merely to review. A successful build alone is insufficient; retry briefly if a just-built preview is not ready.

The preview satisfies the screenshot requirement for its captured viewport/state. Identify evidence by component/revision and observed viewport/state instead of requiring local screenshot filenames. For canvas-only review, the local server, browser-capture sequence, and screenshot-folder conventions below are conditional on needing additional evidence; do not create a local app or duplicate files just to follow those examples. Native canvas diagrams use an available supported canvas capture rather than a component preview.

Apply the review checklist only to evidence actually available. Keep interactions, keyboard behavior, accessibility, and unshown responsive states unverified until tested. Once a design is integrated into application code, render and review that destination application separately; the MagicPath preview remains the design reference.

## Example prompts

- "Review what I just built"
- "Run a design critique on the landing page"
- "Check this against the brief"
- "Here's a screenshot. How does it look?" [paste screenshot]
- "QA pass before I ship this"

## Process

1. **Read the intended experience.** Use the active feature's brief, the orchestrator's handoff, relevant PRODUCT.md/DESIGN.md, acceptance criteria, or established product evidence. Prefer `.design/<feature-slug>/DESIGN_BRIEF.md` or a root `DESIGN_BRIEF.md` when present. Resolve multiple briefs from the requested target; ask only if ambiguity materially changes the review. Missing a named file alone does not require an interview.

2. **Explore the built code.** Examine every component, page, and style file that was created or modified. Scan specifically for:
   - All new or modified components and their relationship to pre-existing components
   - Token/variable usage: are components using shared tokens or hardcoding values?
   - Duplicate components that should be consolidated
   - File naming and organization: do new files follow the project's conventions?
   - Understand what was actually built, not what was planned.

3. **Inspect current screenshots of the running application and capture missing evidence.**

   Visual inspection is **mandatory** for a complete rendered review, within the capture privacy rules above. Reuse current captures with known build/state context. If only user-provided screenshots are available, distinguish visible findings from unverified runtime behavior and report a partial review.

   ### Screenshot Tool Priority

   Use available browser tools according to their actual capabilities and instructions. The following are examples, not prerequisites or a reason to install another browser integration:
   1. **Playwright MCP (preferred).** Use it when the host provides it. It gives precise control over viewport sizing, element or viewport captures, and file naming.
   2. **Another browser tool or in-app browser.** Use its supported capture and viewport controls; do not invent APIs from the examples below.
   3. **Missing capture capability.** If neither valid captures nor a capture tool is available, explain what remains unverified and request only the screenshots needed to complete the scoped review:
      - "I don't have access to a browser tool. To complete the visual review I need screenshots of the running application. Please provide:"
      - Safe component or viewport captures at only the affected sizes; for a broad review, useful defaults are **desktop** (1280px), **tablet** (768px), and **mobile** (375px). Request full-page captures only when the scoped review needs them and all page content is safe.
      - Other theme variants only when the project supports them and the scoped changes affect them
      - Any specific component or interactive state you want reviewed
      - Ask the user to provide only sanitized images through the authorized destination; do not request raw sensitive captures.
      - Deliver any supported code/partial findings while awaiting visual evidence; do not claim the rendered review is complete.

   ### Screenshot Save Location

   Default: write new captures to ignored local task storage, outside tracked repository files and outside shared or synced destinations. Keep reused captures at their existing paths. `<task-capture-dir>` in the examples below stands for that temporary location; it is not a repository path.

   Retain a capture only when it is necessary, sanitized, and its destination is authorized. In that case follow existing project artifact conventions; where a project already keeps safe review evidence beside its brief (for example a `screenshots/` folder next to `.design/<feature-slug>/DESIGN_BRIEF.md`), use that established location for the necessary subset. Do not create a screenshot folder in the repository, or copy captures into one, just to follow an example.

   Use descriptive filenames that encode what was captured, wherever the capture lives:

   ```
   <task-capture-dir>/
   ├── review-homepage-desktop-1280.png
   ├── review-homepage-tablet-768.png
   ├── review-homepage-mobile-375.png
   └── review-card-component-hover.png
   ```

   ### Screenshot Capture Protocol

   **a. Navigate to the application.** Ask the user for the URL if not obvious from the project (e.g., `http://localhost:3000`). Use `browser_navigate` to open it.

   **b. Inspect responsive breakpoints.** Use the project's target devices and scope. For a broad review without an established matrix, these three viewports are useful defaults; a narrow change needs only affected layouts and plausible regressions. These widths do not substitute for a WCAG reflow/zoom test:

   | Breakpoint | Width × Height | Filename suffix |
   | ---------- | -------------- | --------------- |
   | Mobile     | 375 × 812      | `-mobile-375`   |
   | Tablet     | 768 × 1024     | `-tablet-768`   |
   | Desktop    | 1280 × 800     | `-desktop-1280` |

   Use the available tool's supported controls to set the viewport and capture the relevant element or viewport. Use a full-page capture only when the review requires it and the entire page is safe. Write captures to `<task-capture-dir>`; retain only necessary sanitized evidence at an authorized destination.

   **Playwright MCP example sequence** (a broad review of a safe, synthetic-data surface; capture only the viewports in scope):

   ```
   1. browser_navigate → { url: "http://localhost:3000" }
   2. browser_resize   → { width: 1280, height: 800 }
   3. browser_take_screenshot → { type: "png", filename: "<task-capture-dir>/review-homepage-desktop-1280.png", fullPage: false }
   4. browser_resize   → { width: 768, height: 1024 }
   5. browser_take_screenshot → { type: "png", filename: "<task-capture-dir>/review-homepage-tablet-768.png", fullPage: false }
   6. browser_resize   → { width: 375, height: 812 }
   7. browser_take_screenshot → { type: "png", filename: "<task-capture-dir>/review-homepage-mobile-375.png", fullPage: false }
   ```

   **c. Capture interactive states (when relevant).**
   - Hover states on buttons, cards, links
   - Focus states on form fields
   - Open states on dropdowns, modals, menus
   - Error/success states on forms
   - Loading and empty states

   **d. Inspect other themes in scope.** Only themes the approved project requirements include and the scoped changes affect; a project without dark mode needs none. Mark the theme in the filename (for example `-dark-mode`).

   **e. Capture specific components.** If the review focuses on a particular component, use the `element` and `ref` parameters to screenshot just that element.

   **f. Check keyboard focus across layout changes (when relevant).** Run this on the live view wherever a layout change in scope can move, hide or recreate a control that may hold focus. Common cases include a selected item whose details switch between side-by-side and inline, navigation that collapses into a menu, and a panel that becomes a drawer or tabs.
   - Find the actual boundaries from the project's breakpoints, container queries or layout logic. The default widths in step b can sit on one side of a boundary and miss it.
   - Check both directions separately. Before each crossing, use the keyboard to focus a control that may move or be replaced. Repeat with a stable control where applicable.
   - Resize the same live view across the boundary. Do not reload, click, refocus or reset state during a crossing.
   - After the layout settles, inspect `document.activeElement` or the equivalent before pressing another key. Verify that focus is visible and unobscured and that selection and relevant state persist. Then press the next navigation key and check that focus continues from the logical place.
   - Expect focus on the same logical target, with selection and relevant state retained. If the original target no longer exists in the new layout, expect an intentional accessible fallback such as the control that now represents or reveals it. Report focus lost to `BODY`, a jump to an unrelated element, and focus stolen from the stable control.
   - Record a short note with the build, the control, the before and after widths, the direction and the observed outcome. A screenshot is needed only when it adds proof. Describe the observed behavior and cite a criterion only when the recorded baseline and authoritative guidance support it.
   - If live resizing or active-element inspection is unavailable, as with static screenshots or a MagicPath preview, mark this check unverified.

   ### Analyze Every Screenshot

   After capturing, visually analyze each screenshot against the design brief. For each screenshot:
   - Compare against the brief's aesthetic direction
   - Check visual hierarchy: is the most important element the most prominent?
   - Check spacing consistency: do margins and padding look even and intentional?
   - Check color: does the palette match the brief's direction?
   - Check typography: are font sizes, weights, and spacing visually correct?
   - Check responsive adaptation: does the layout properly reorganize (not just shrink)?
   - Note rendering issues that code review alone would miss (font loading failures, broken images, layout overflow, z-index problems, incorrect border-radius, color mismatches)

   Reference specific evidence in the review output so findings are traceable: a screenshot filename, or the component/revision and viewport/state for a MagicPath preview.

4. **Run the review checklist below.** For each category, note what passes and what needs refinement. Be specific. Reference exact components, files, line numbers, and evidence references.

5. **Produce a prioritized refinement list.** Group issues by severity:
   - **Must fix**: Broken functionality, accessibility failures, major deviations from the brief.
   - **Should fix**: Inconsistencies, missing states, responsive issues.
   - **Could improve**: Polish, animation refinement, typography fine-tuning.

6. Update the existing review artifact following project conventions. Otherwise, when a durable report is useful, save `DESIGN_REVIEW.md` beside the feature brief or in the project root. Identify new and reused evidence with its capture/build context: the path of reused or retained captures, the component/revision for MagicPath previews, and a description for temporary captures that were not retained. Do not retain or commit a capture only so the report can link to it. A narrow review can be delivered directly in chat. Share this evidence with `ui-ux-scorecard` when a scored assessment applies.

## Review Checklist

### Visual Hierarchy

- Is the most important content the most visually prominent on each page/view?
- Does the type scale create clear levels of importance (heading, subheading, body, caption)?
- Do interactive elements (buttons, links, inputs) have enough visual weight to be found without hunting?
- Is there a clear reading order? Can you trace where the eye goes first, second, third?

### Consistency

- Are spacing values consistent? Check padding and margins against the established scale (4px/8px base or whatever the project uses).
- Are colors used consistently? Check that the same semantic meaning always maps to the same color (primary actions, errors, success states, disabled states).
- Are border radii, shadow values, and font sizes reused from a shared set, or are there one-off values?
- Do similar components look and behave similarly? (e.g., all cards, all form fields, all buttons within a category.)

### Aesthetic Fidelity

- Does the implementation match the approved aesthetic direction or incumbent design system?
- Would someone looking at this immediately recognize the intended aesthetic direction?
- Are there elements that break the aesthetic (a generic component in an otherwise distinctive interface, a conflicting font, an out-of-place color)?
- Does the level of detail match the philosophy? (Minimalist designs should not have unnecessary decoration. Maximalist designs should not have empty, unfinished areas.)

### Component Quality

- Do existing components from the codebase appear correctly, or were they reimplemented?
- Are new components following the same API patterns (props, naming, file organization) as existing ones?
- Are there duplicate components that should be consolidated?

### States and Interactions

- Do interactive elements have all necessary states: default, hover, focus, active, disabled?
- Do form fields have states for: empty, filled, error, success, disabled?
- Are loading states handled? Empty states?
- Do transitions and animations match the philosophy's motion guidelines?
- Is there visual feedback for every user action?

### Responsive Behavior

- Were representative high-risk states populated before testing, such as long labels, full lists, open panels and error messages?
- Do the expected targets actually exist in each tested view? Report missing test setup, an absent fixture, an unresolved selector or an untested state as unverified coverage. A required control confirmed absent in the correctly populated state is a finding and an observed failure. Missing coverage never passes silently.
- Does the layout work at the project's supported viewports in scope (broad-review defaults: mobile 375px, tablet 768px, desktop 1280px+)?
- Do components adapt appropriately? (Not just shrink, but reorganize when needed.)
- Where something crosses a container or viewport edge, is it intended decorative bleed or clipped content? Report clipped content and controls as findings.
- Are actual touch hit areas adequate for the intended users? Distinguish a project's larger-target preference from WCAG 2.2 AA 2.5.8 (24x24 CSS pixels with exceptions) and AAA 2.5.5 (44x44 with exceptions).
- Does text remain readable at the relevant breakpoints, text sizes and zoom? Judge line length and density against the content and users rather than a universal character limit.
- With text enlarged to 200%, is the view free of overlap and vertical clipping, are controls still usable and does a representative task still complete? Scroll width is only one of these checks. Name the method used, since root text simulation, actual text resize, browser zoom and reflow are separate tests.

### Accessibility

- Color contrast: Do combinations meet the recorded baseline? At WCAG AA that is 4.5:1 for text and 3:1 for large text (1.4.3), plus 3:1 against adjacent colors for the visual information needed to identify UI components and their states, and for the parts of graphics needed to understand content (1.4.11), not for every visible boundary. Exceptions apply: for example inactive controls, pure decoration, logotypes, unmodified browser-default styling, and graphics whose specific presentation is essential. For text over an image or gradient, measure the effective foreground against the actual composited pixels behind it, across the materially different relevant states and crops and including the worst case. The computed foreground color alone works only for opaque unblended text. Otherwise account for foreground alpha, ancestor opacity and blending over the sampled pixels. Do not treat antialiased glyph edges as evidence of the foreground. Use existing safe captures where they show those states. A visual impression never counts as a measurement. Where suitable measurement is unavailable, report that contrast as unverified.
- Keyboard navigation: Can every interactive element be reached and activated with keyboard alone, without a focus trap?
- Focus indicators: Is keyboard focus visible, not entirely hidden behind sticky or overlaid content, and styled consistently?
- After a live resize across each relevant boundary, checked separately in each direction, does keyboard focus stay on the same logical target or an intentional fallback, with selection and state retained (step 3f)? Unverified without live testing.
- Semantic HTML: Do headings reflect the content structure? Are landmarks used (main, nav, header, footer)? Are form labels associated?
- Screen reader: Do informative images have text alternatives? Do icon-only controls have accessible names? Are decorative elements hidden from assistive technology?
- Motion: Does nonessential animation respect relevant user preferences? Distinguish product reduced-motion policy and AAA interaction-animation guidance from the separate A requirements for automatic motion and flashes.

For criterion-specific verification and evidence boundaries, use the recorded baseline and authoritative guidance; when scoring, consult the scorecard's [verification guide](../ui-ux-scorecard/references/verification.md). Screenshots and automated scans alone do not establish a pass. Scope omissions remain unverified, not N/A.

### Typography

- Is the font actually loading? (Check for FOIT/FOUT flash.)
- Are line lengths comfortable for the content and users (45-75 characters is a common heuristic for long-form body text, not a requirement)?
- Is line height appropriate (1.4-1.6 for body, tighter for headings)?
- Is the type scale intentional, or are there arbitrary sizes?

### Themes (only those in scope)

Theme scope follows the approved project requirements. Review only the themes the project supports and the scoped changes affect. A missing dark mode, theme toggle, or `prefers-color-scheme` support is not a finding unless the requirements call for it.

- If the project has dark mode tokens, are they applied correctly?
- Do themed color values use the project's tokens or variables (not hardcoded values that won't switch)?
- Does the dark palette feel intentional for the chosen direction, or is it a simple inversion?
- Are shadows adjusted for dark mode (darker, more transparent)?
- Do text, controls, and accent colors keep sufficient contrast in each theme in scope?
- Does the theme mechanism the project specifies (a toggle, `prefers-color-scheme`, or both) work as intended?

### Mobile Usability

- Does the chosen layout strategy preserve content and operation on supported mobile devices? Either media-query direction can be appropriate.
- Does the layout avoid unintended horizontal scrolling at relevant widths, with legitimate two-dimensional regions handled deliberately?
- Is navigation adapted for mobile (not just a desktop nav that overflows)?
- Are touch targets usable and do they satisfy the applicable baseline, including its exceptions?
- Is text legible and resizable without losing content or functionality? Treat font-size defaults as project choices rather than universal WCAG requirements.

## Output Format

```markdown
# Design Review: [Feature/Page Name]

Reviewed against: [brief or other intent source]
Philosophy: [named philosophy, if the project chose one]
Date: [date]

## Evidence Reviewed

| Evidence                                       | Viewport / State   | Source                                       | Description     |
| ---------------------------------------------- | ------------------ | -------------------------------------------- | --------------- |
| [`review-[page]-desktop-1280.png` or revision] | Desktop (1280×800) | [reused / temporary / retained / MagicPath]  | [what it shows] |
| [`review-[component]-[state].png` or revision] | [viewport / state] | [reused / temporary / retained / MagicPath]  | [what it shows] |

> List only the evidence actually reviewed. Give a path only for reused captures and for sanitized captures retained at an authorized destination; describe temporary captures by build and state instead of saving them.
> Not verified: [viewports, states, themes, or behaviors left untested].

## Summary

[2-3 sentences on overall quality and the biggest finding.]

## Must Fix

1. **[Issue]**: [Specific description with file/component reference]. See [evidence reference]. _Fix: [concrete suggestion]._

## Should Fix

1. **[Issue]**: [Description]. See [evidence reference]. _Fix: [suggestion]._

## Could Improve

1. **[Issue]**: [Description]. _Suggestion: [idea]._

## What Works Well

[Note the strongest aspects of the implementation. This is not padding. Designers need to know what to keep doing.]
```
