# Provenance

This skill is a modified copy of [pbakaus/impeccable](https://github.com/pbakaus/impeccable) 4.13.16 by Paul Bakaus, licensed under Apache-2.0. See `LICENSE`.

## Input comparison

Before packaging, the release coordinator compared the installed copy with the upstream git tree for `skill-v4.13.16` at `df119e726bdb4cb2d3a86a9c45b91eaaaabb5135`. Of 69 files, 49 matched directly, `scripts/impeccable.cmd` matched after line ending normalization, and 19 already differed.

The coordinator also found the checksums in `scripts/engine-checksums.txt` identical to those in npm `impeccable@4.13.16`. The engine binary is not included and was not tested.

## Modified files

These 19 files carry a modification notice.

- `SKILL.md` adds local policy and workflow coordination.
- `agents/openai.yaml`, `agents/impeccable_finish_reviewer.toml`, and `reference/degraded/finish-reviewer.md` adjust defaults and review ownership.
- These files in `reference/` adapt their workflows to local policy. `audit.md`, `craft-floor.md`, `critique.md`, `document.md`, `extract.md`, `generate.md`, `init.md`, `live.md`, `new-work.md`, `new-work-comp.md`, `new-work-world.md`, `polish.md`, `routing.md`, `shape.md`, `visualize.md`

## Packaging edits

Packaging added the modification notices to those files. It also changed `SKILL.md` to use portable paths, require consent for engine downloads, and give offline guidance.

`PROVENANCE.md`, `NOTICE.md`, `ehmo-LICENSE`, and `modern-LICENSE` were added to the skill folder. Launchers and scripts were not changed.

## Changes after the input comparison

These edits were made on 2026-12-22, after the comparison and packaging described above. They are not part of its counts or of the 19-file list.

- `reference/audit.native.md` now carries a modification notice, which brings the number of files with one to 20. It assigns coordinated rendered QA to Design Review, adds capture rules, keeps review-only requests from running fixes, and requires the user's permission before a report is sent to hosted storage.
- `reference/new-work.md`, already in the list above, no longer closes with the `FOUNDATIONS_CONNECT` promotion.
- `reference/audit.md` and `reference/critique.md`, also in that list, now require the user's permission before hosted saving, as the native audit does. The rule also covers their `detect` commands, which can save to hosted history. Without permission, the scan or saved copy is skipped and the report says so.
- `SKILL.md` Local policy now applies the hosted saving permission rule to every reference, including the `detect --json` step in new-work, and keeps it separate from engine download consent.

## Included third-party material

- `NOTICE.md` is the original notice from upstream commit `e5dff61ece40654c2c8e7eb0b8149eab3c3b25f7`. Its `skill/reference/` paths correspond to `reference/` here. The browser extension it describes is not included.
- `reference/ios.md` and `reference/android.md` derive from [ehmo/platform-design-skills](https://github.com/ehmo/platform-design-skills) under MIT. See `ehmo-LICENSE`.
- `scripts/modern-screenshot.umd.js` is byte-identical to `dist/index.js` from npm `modern-screenshot@4.7.0` under MIT. See `modern-LICENSE`.
