# Provenance

This skill is a modified copy of UI UX Pro Max v2.15.0. `LICENSE` is its MIT license, copyright 2024 Next Level Builder.

## Input comparison

Before packaging, the release coordinator compared the installed copy with the upstream git tree at `a38d04c3d5c298c851dbe5e6ee1965ee3de42cb5`. Of 76 files, 72 matched directly, including `LICENSE`. These four already differed.

- `SKILL.md`
- `references/pro-rules.md`
- `references/quick-reference.md`
- `scripts/evaluate-relevance.py`

## Packaging edits

Packaging changed the provenance wording in `SKILL.md` and `references/quick-reference.md`, added this note, and removed Python bytecode caches. Scripts and data were not changed.

The comparison covers file contents at that revision. It does not verify the accuracy of the design data.

`scripts/refresh-google-fonts.py` can use the network and is a maintenance tool. Font and icon sources are recorded in `data/google-font-licenses.json` and `data/data-provenance.json`.
