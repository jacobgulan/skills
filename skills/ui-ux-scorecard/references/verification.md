# Evidence and verification boundaries

Read when gathering evidence, judging accessibility/performance or resolving conflicting review advice. Sources verified 2026-10-02. Recheck current official sources when updating the baseline, making a current-standards claim, or resolving a disputed requirement; preserve the recorded baseline when comparing versions.

## Evidence contract

Record the implementation identifier, route/task, state, viewport/zoom, browser/OS/input method and relevant assistive technology. A commit alone is insufficient for a dirty checkout; add the working-tree/build identity or capture time and changed scope. Each finding needs expected behavior, observed behavior, reproduction steps, affected users and an evidence path or log.

| Claim | Suitable evidence | Insufficient by itself |
|---|---|---|
| Visual hierarchy, clipping, rendered fonts | Current rendered captures with real content | CSS/code alone |
| Keyboard/focus, recovery, task outcome | Runtime action sequence and result | Screenshot, static DOM or intended handler |
| Semantics and announcements | Accessibility-tree inspection plus relevant runtime/assistive-technology checks | ARIA attributes alone or simulated screen-reader narration |
| Contrast and target geometry | Computed colors and actual hit area, with criterion exceptions evaluated | Screenshot antialiasing or icon glyph size |
| Performance | Named measurements with environment, repetitions/aggregation and scope | Optimized-looking code or one screenshot |
| Comprehension, satisfaction, real-world success | Actual user research or suitable analytics with definitions and sample | An agent pretending to be a persona |

Use risk-based representative tasks and states. Include critical paths and material branches, default/loading/empty/error/success states, and interactions introduced or changed by the feature. Inspect narrow/wide layouts and intermediate behavior where layout changes. Test themes only when supported; record excluded combinations. Do not require every state/device combination for a small scope.

## Accessibility

[WCAG 2.2 Recommendation, 12 December 2024](https://www.w3.org/TR/2024/REC-WCAG22-20241212/) is the verified baseline. [WCAG 3.0, 10 September 2026](https://www.w3.org/TR/2026/WD-wcag-3.0-20260910/) is a Working Draft, not a replacement requirement. Normative success criteria and their exceptions take precedence over simplified skill checklists. Supporting Understanding documents and ARIA practices are informative. Project requirements can exceed this skill's default AA baseline.

An accessibility review needs automated and suitable manual checks. [W3C's evaluation overview](https://www.w3.org/WAI/test-evaluate/) explains why tools alone cannot determine accessibility. [WCAG-EM 2.0](https://www.w3.org/TR/2026/NOTE-wcag-em-2-20260723/) supports explicit scope and representative evaluation; sampled checks do not justify a whole-site conformance claim. Participation by people with disabilities adds experience evidence rather than replacing criterion evaluation.

Use the exact criterion and level when reporting a failure:

- **Keyboard/focus:** operate relevant controls with the expected keys; check traps, meaningful order, visible focus and obstruction, dialog entry/exit and restoration. See [APG keyboard guidance](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/). Visible focus and not-entirely-obscured focus are AA; fully unobscured focus and quantified focus appearance are AAA. Do not impose a universal two-pixel focus rule as AA.
- **Targets:** [2.5.8, AA](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) uses 24 × 24 CSS pixels with specific spacing, equivalent-control, inline, user-agent and essential exceptions. Measure the hit area. The 44 × 44 criterion (2.5.5) is AAA with exceptions; larger targets can be a product usability choice. Do not mark every target below 44 pixels an AA failure.
- **Text contrast:** [1.4.3, AA](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) uses 4.5:1, or 3:1 for large text (18pt or 14pt bold), subject to exceptions. Compare unrounded values for the effective foreground on the actual composited background. The computed foreground color alone works only for opaque unblended text. Otherwise account for foreground alpha, ancestor opacity and blending over the sampled pixels. Do not treat antialiased glyph edges as evidence of the foreground. For text over an image or gradient, sample the composited pixels directly behind the text, across the materially different relevant states and crops and including the worst case. Reuse current captures that show those states, and keep the capture rules for any new one. Eyeballing never substitutes for measurement. If appropriate measurement is unavailable, mark the check unverified. Meaningful component/graphic cues have the separate [1.4.11 non-text rule](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html); not every decorative border must meet it.
- **Reflow and text:** [1.4.10, AA](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) tests vertically scrolling content at 320 CSS pixels wide (or horizontal content at 256 high), with necessary two-dimensional-region exceptions. A 375px screenshot is not that test. Check 200% text resizing separately and preserve content/function. That check covers overlap, vertical clipping, usable controls and a representative task as well as scroll width. Record the method used. Root font-size simulation, actual text resize, browser zoom and reflow are separate tests, and each supports only its own claim. A data table exception does not exempt its surrounding controls or page.
- **Errors and authentication:** [3.3.1](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html) requires textual identification/description of detected errors, not a prescribed layout. Test announcements and recovery. [3.3.8, AA](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html) includes alternatives and assistance for cognitive tests; examine paste/password-manager support and the complete login/recovery process. Do not claim all CAPTCHAs are prohibited.
- **Motion and alternatives:** disabling nonessential interaction animation under [2.3.3](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html) is AAA; reduced-motion support may be a product policy. Automatically moving content and flashes have separate A requirements. Verify non-dragging alternatives where the AA dragging criterion applies. A reduced-motion CSS rule alone does not prove these checks passed.
- **Assistive technology:** choose environments from product users and supported platforms. Record actual tool/browser versions and tasks. If unavailable, leave those checks unverified; do not label a DOM review as a screen-reader test. See [GOV.UK testing guidance](https://www.gov.uk/service-manual/technology/testing-with-assistive-technologies), whose specific support matrix is service-specific.

This is a targeted verification guide, not the complete WCAG checklist. Discover other applicable requirements from the actual content and baseline. A verified required criterion failure means the accessibility readiness check fails; that is this rubric's policy. WCAG conformance and legal compliance are different claims, neither established by an ordinal score.

## Performance

[Google's Core Web Vitals guidance](https://web.dev/articles/vitals) identifies good thresholds of LCP ≤2.5 seconds, INP ≤200ms and CLS ≤0.1, assessed at the 75th percentile separately for mobile and desktop. Report all three when making a CWV claim. Other budgets can matter for the product.

[Lab and field evidence differ](https://web.dev/articles/lab-and-field-data-differences). Record URL versus origin scope, device, period and population for field data. Record tool/version, device/network settings, tested interactions and repeated-run summary for lab data. A local product can be judged against a declared lab budget with field evidence explicitly unavailable; absence of field data does not automatically block a development handoff unless field verification was required. Do not substitute Lighthouse totals or TBT for measured field INP.

Source review can identify likely causes and guide measurement, but it cannot prove a speed improvement. If no performance evidence exists, keep P unverified. If the user requests a deliberately visual-only scope, identify that exclusion rather than relabeling performance inapplicable.

## Calibration

For consequential decisions or rubric maintenance, independently score the same raw cases before sharing conclusions. Compare agreement at the criterion/dimension and severity level; adjudicate with evidence and retain unresolved differences. Include deliberate density, justified N/A, missing evidence, and polished-but-broken examples. These exercises test instruction clarity. Predictive validity requires later comparison with human reviewers and observed user outcomes; neither multiple agents nor consistent arithmetic supplies it.
