# Release checklist

Complete every item before publishing. An open rights item blocks publication.

## Rights

- [x] The owner confirmed directing AI-assisted development of the six original skills listed in [THIRD_PARTY.md](THIRD_PARTY.md).
- [x] The owner selected Apache-2.0 for original work. The full license accompanies the repository and each original skill.
- [x] The owner confirmed directing AI-assisted development of supporting materials and local adaptations and reported no known unauthorized third-party or proprietary content.
- [ ] Obtain separate approval to publish.
- [x] Every third-party skill folder contains its `LICENSE`.
- [x] `impeccable` also contains `NOTICE.md`, `ehmo-LICENSE` and `modern-LICENSE`.
- [x] The complete tree at the pinned Designer Skills revision includes a license and no upstream `NOTICE` file.
- [x] Modified Apache-2.0 files carry prominent change notices.
- [x] Copyright lines in `THIRD_PARTY.md` match the packaged license files, with no inferred names.
- [x] Comparison revisions agree across `THIRD_PARTY.md`, skill files and `PROVENANCE.md` files.

## Developer checks

Run both from the repository root. Use `py -3` in place of `python3` on Windows.

```sh
python3 tools/build.py --check
python3 -B -m unittest discover -s tests
```

- [ ] Both commands pass on the exact files to be released.

## Contents

- [ ] Every skill is at `skills/<name>/SKILL.md`, and its folder matches its `name`.
- [ ] Run the writing-rule parity test and the knowledge base, Python example and offline delegation suites. Check each optional bundle in an empty destination.
- [ ] `practice` contains 3 skills, `delegation` contains 1 and `everything` contains 17.
- [ ] `core` contains 4 skills and `full` contains 13.
- [ ] `manifest.json` lists every packaged skill file with its current SHA-256 hash.
- [ ] Frontend names and bundles in `docs/routes.json` match the manifest and orchestrator.
- [ ] `frontend-design`, `jezweb-design-review` and engine binaries are absent from the package.
- [ ] A scan finds no secrets, personal paths, private notes or unneeded identifying information. Required attribution stays.

## Installer

Use temporary folders outside the release folder, not real skill roots.

- [ ] `core` and `full` install to a new `--dest` and pass `--check`.
- [ ] `--dry-run` changes nothing.
- [ ] Each host and project option resolves to the documented path.
- [ ] `--check` detects a changed file and a missing file.
- [ ] `--update` creates the documented backup, and the manual restore steps recover it.
- [ ] A failed restore step stops without copying over the current skill.
- [ ] Project instruction files stay unchanged.
- [ ] Commands work with Python 3.10 on Windows and in WSL or Linux.

## Host behavior

Record the host, version and operating system for each test.

- [ ] A new session lists the installed skills with no duplicate copies.
- [ ] A small fix keeps the design system and creates no brief or task plan.
- [ ] `grill-me` finds `grilling` and stays within the requested scope.
- [ ] `design-flow` runs only on explicit request.
- [ ] A `core` install completes ordinary work without optional skills.
- [ ] A missing optional skill requested by name is disclosed, with an offer to continue or wait.
- [ ] An autonomous `design-flow` run skips and reports a missing planning phase, and leaves a missing build or review phase incomplete.
- [ ] Missing rendering tools lead to an incomplete review, not a pass.
- [ ] The agent discloses the Impeccable engine download and asks before the launcher's first run.
- [ ] Declining the download leads to the offline fallback, with skipped checks reported.

## Documentation

- [ ] Links resolve, Mermaid diagrams render and text equivalents match.
- [ ] Commands and flags match the final `install.py`.
- [ ] The release candidate notice in the README reflects the final decision.
