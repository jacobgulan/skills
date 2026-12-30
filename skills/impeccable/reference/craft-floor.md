<!-- Modified from pbakaus/impeccable 4.13.16 (Apache-2.0). See PROVENANCE.md for the changes. -->

# Craft floor

Load this after direction is settled; build without announcing it. A pinned brief, an approved incumbent design system, or the committed visual world overrides anything here except a marked ban; your own habit does not. On refinement and narrow work, keep the incumbent tokens, terminology, assets, motion, and behavior, and do not rewrite out-of-scope elements to satisfy this file. When the design hook is active, act on its mechanical findings instead of re-auditing them.

## Verify

Check these together in each batched look at the render (web: `.agents/skills/impeccable/scripts/impeccable shot <page or url>`), not as separate screenshot trips. Before any capture, automatic tool output included, apply the user's and project's screenshot rules: a safe synthetic or sanitized surface only, the smallest necessary scope, never the full desktop, temporary files in ignored local storage outside shared or synced folders, and only necessary, authorized, sanitized evidence retained. In the coordinated frontend workflow Design Review owns the one scoped rendered QA: reuse its current evidence for these checks, batch the fixes, and confirm the affected checks once instead of adding another capture round. When the app cannot run, start with committed visual-regression goldens or screenshot fixtures; verify target and freshness against current tokens, CSS, components, or assets, resolve conflicts, and compare theme/variant captures.

- **Contrast:** body/placeholder ≥4.5:1, large text ≥3:1. On colored surfaces, tint secondary text from that hue or foreground; never gray.
- **Depth:** shadows carry an offset and soft blur; zero-offset colored halos are decoration.
- **Spacing:** tight groups, generous separation, more space above a heading than below it. Check computed values.
- **Type:** body measure 65-75ch, display max 6rem, tracking floor -0.04em, balanced headings, clear scale/weight steps. Test real copy at every breakpoint and fix overflow.
- **Motion:** preserve the established motion system and user preferences; add motion only when it clarifies state, interaction, or an approved expressive goal, and no new animation is required. Operate and Read surfaces prioritize useful state feedback. Where a new world or the brief authorizes expressive motion: one authored moment, not scattered effects or identical section fades; exponential ease-out from a visible default; reach past transform/opacity (blur, backdrop-filter, clip-path, mask, shadow) when smooth and accessible.
- **States:** hover, disabled, loading, error, empty, plus real content, working controls, responsive layout, keyboard focus.
- **Browser surfaces:** theme text selection, caret, scrollbars, focus rings, underline offset, and tabular numerals from the palette instead of shipping browser defaults on new or replacement worlds; inside an incumbent system follow its conventions and do not add these unasked.
- **Imagery:** each raster holds up at its largest rendered size and the relevant pixel density, judged on the source region left after cropping or sprite slicing. Small-screen crops keep the subject. Intentional effects and incumbent assets stand.
- **Copy:** the product's own language; controls name their action; errors name problem and recovery. Ask before replacing factual copy or adding claims.
- **Coverage:** every brief requirement present and findable within seconds.

## Refuse

Category defaults, not bans (except where marked ban): the brief or the approved incumbent system can earn them; unchosen in work you are authoring, rewrite the element.

Page scaffolds:

- Same-size icon+heading+text card grids as page structure. Check that containers clarify grouping; keep nested cards only when the approved system or the task justifies them.
- Hero-metric template: big number, small label, supporting stats, accent.
- A redundant kicker or eyebrow above a heading: delete the label. Retain it when it carries useful context or belongs to the approved design system.
- Section numbers (01 / 02 / 03) unless sequence carries needed information.
- Modals for tasks needing neither interruption nor protected focus.

Surface habits:

- Gradient text (use weight or size).
- Glass and blur as decoration rather than a specific effect.
- A bar down one side of a rounded box (one-sided border, inset shadow, or pseudo-element), any color or state. Use a full border, tint, or leading icon/label.
- Hard offset shadows (`box-shadow: 4px 4px 0`) outside a genuinely neobrutalist world.
- Sparklines, progress rings, and soft-shadowed rounded rectangles standing in for content.
- Monospace as a "technical" costume rather than for code, data, or measurement.
- System display faces (Impact, Arial Black, platform sans) as an own-world display voice. Source and self-host a matching face (Google: `.agents/skills/impeccable/scripts/impeccable font-fetch <Family>`); closest installed font is a failure.
- Unicode glyphs or emoji standing in for icons. Draw icons from a real library or authored SVG in one consistent stroke and weight.
- Geometric masks (circle, polygon, radial-gradient cutout) approximating an organic photographic contour; derive an alpha matte or produce a cut-out asset.
- Loaded symbols as ornament (ban): emblems tied to militarism, supremacy, or hate movements (e.g. Rising Sun rays, Confederate battle flag, Nazi-era insignia or stylised variants); reach for neutral forms instead. Factual documentation stays as is.
- Light or dark picked by category instead of the physical use scene (who, where, ambient light).

- Tracking stops at -0.04em (-0.02 to -0.03em usually reads better).
- Declare elevation once: border or shadow (no 1px border under a wide soft shadow). Use incumbent radius and control-shape tokens; 12-16px card radii and pill small controls are the default only where no system sets them.
- Real illustration or none. No sketch-style SVG scenes, `loose-sketch`/`doodle` classes, or `feTurbulence` grain. Crisp geometric vector shapes, diagrams, animated linework, and shaders stay allowed; shaded, perspectived, or figure-bearing illustrations are pictures, not geometry.
- Backgrounds are surfaces textured only from the subject's world; `repeating-linear-gradient` stripes and two-axis grids need an actual canvas, map, blueprint, or measuring tool under them.
- Claims and configuration come from supplied truth; label illustrative values honestly. Naming a concept and then ironizing it is not a claim.

The floor holds mechanics, not direction. With every check green, spend the page on the committed world; when torn between refined and committed, commit.
