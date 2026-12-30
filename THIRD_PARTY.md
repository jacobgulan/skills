# Sources and rights

This file records where each packaged skill comes from and which terms apply.

## License scope

The project’s original contributions are licensed under the [Apache License, Version 2.0](LICENSE) (SPDX identifier `Apache-2.0`). The six owner-directed skills below were developed with AI assistance. Each includes the license for standalone installation.

Third-party works and adaptations distributed under their existing licenses retain those terms and notices. The project license does not extend to external materials cited in guides, research notes or examples.

## Supporting materials and sources

The owner directed AI-assisted development of the documentation, installer, developer tools, tests, reference materials, examples and local adaptations. The Python skill’s [source catalog](skills/arjancodes-python/references/source-catalog.md) records sources for its synthesis. The scorecard’s [rubric](skills/ui-ux-scorecard/references/rubric.md) identifies its research sources.

## Rights by skill

| Skill | Source | Terms |
|---|---|---|
| `frontend-design-orchestrator` | Owner-directed development | Apache-2.0 for original work |
| `ui-ux-scorecard` | Owner-directed development | Apache-2.0 for original work |
| `context-discipline` | Owner-directed development | Apache-2.0 for original work |
| `knowledge-base-builder` | Owner-directed development | Apache-2.0 for original work |
| `arjancodes-python` | Owner-directed development | Apache-2.0 for original work |
| `smart-delegate-dynamic` | Owner-directed development | Apache-2.0 for original work |
| `design-brief` | Adapted from Designer Skills | Apache-2.0 upstream |
| `design-flow` | Adapted from Designer Skills | Apache-2.0 upstream |
| `design-review` | Adapted from Designer Skills | Apache-2.0 upstream |
| `design-tokens` | Adapted from Designer Skills | Apache-2.0 upstream |
| `information-architecture` | Adapted from Designer Skills | Apache-2.0 upstream |
| `brief-to-tasks` | Adapted from Designer Skills | Apache-2.0 upstream |
| `designer-frontend-design` | Adapted and renamed from `frontend-design` in Designer Skills | Apache-2.0 upstream |
| `grill-me` | Matt Pocock's skills | MIT upstream |
| `grilling` | Matt Pocock's skills | MIT upstream |
| `impeccable` | Impeccable, with the components listed below | Apache-2.0 and MIT upstream |
| `ui-ux-pro-max` | UI UX Pro Max | MIT upstream |

## Upstream projects

These revisions are comparison sources. They do not mean that a packaged copy is identical to upstream. Known changes are recorded in the skill files or their `PROVENANCE.md`.

| Project | Comparison source | License | Copyright notice |
|---|---|---|---|
| Designer Skills | [`julianoczkowski/designer-skills` at `c259656c76d9758d7ead46b0d2f125cbe84f8665`](https://github.com/julianoczkowski/designer-skills/tree/c259656c76d9758d7ead46b0d2f125cbe84f8665) | Apache-2.0 | Copyright 2026 Julian Oczkowski |
| Matt Pocock's skills | [`mattpocock/skills` at `6634aff3416b6cd9cc6ac825ab68349096ff35eb`](https://github.com/mattpocock/skills/tree/6634aff3416b6cd9cc6ac825ab68349096ff35eb) | MIT | Copyright (c) 2026 Matt Pocock |
| Impeccable | [`pbakaus/impeccable` `skill-v4.13.16` at `df119e726bdb4cb2d3a86a9c45b91eaaaabb5135`](https://github.com/pbakaus/impeccable/tree/df119e726bdb4cb2d3a86a9c45b91eaaaabb5135) | Apache-2.0 | Copyright 2025 Paul Bakaus |
| UI UX Pro Max | [`nextlevelbuilder/ui-ux-pro-max-skill` v2.15.0 at `a38d04c3d5c298c851dbe5e6ee1965ee3de42cb5`](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/a38d04c3d5c298c851dbe5e6ee1965ee3de42cb5) | MIT | Copyright (c) 2024 Next Level Builder |

### Components inside Impeccable

| Component | Use | License | Copyright notice |
|---|---|---|---|
| [`ehmo/platform-design-skills`](https://github.com/ehmo/platform-design-skills) | Source for the iOS and Android reference files, distilled and rewritten by Impeccable | MIT | Copyright (c) 2026 |
| [`qq15725/modern-screenshot`](https://github.com/qq15725/modern-screenshot), npm `modern-screenshot@4.7.0` | Bundled screenshot script | MIT | Copyright (c) 2021-present wxm |

The `ehmo` license names no copyright holder after the year. Impeccable's notice credits ehmo as the author. This file does not infer a copyright holder.

Impeccable's upstream notice also covers browser extension fonts and consent rules. Those extension files are not in this package.

## Not included

- **Impeccable engine binaries.** The launcher may download a version-pinned engine from the upstream project on first use. The skill directs the agent to disclose this and ask first. Upstream terms apply to that download.
- **MagicPath and rendering tools.** Your host provides these under their own terms.
- **The upstream `frontend-design` skill under its original name.** Only the renamed adaptation above is included.

## License texts

- The [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) applies to the Designer Skills and Impeccable upstream work. Each of those skill folders includes a `LICENSE` file.
- The MIT text below applies to the four MIT projects listed above, together with their copyright notices. The original files are `LICENSE` in `grill-me`, `grilling` and `ui-ux-pro-max`, plus `ehmo-LICENSE` and `modern-LICENSE` in `impeccable`.
- Impeccable's upstream notice is at `skills/impeccable/NOTICE.md`.

### MIT License

```text
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
