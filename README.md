# Agent skills for design, documentation and development

Choose a frontend workflow, documentation and Python tools, or opt in to multi-model delegation. The default frontend set takes work from request to rendered review. One router, `frontend-design-orchestrator`, picks the smallest useful workflow, keeps your existing design system and avoids repeating finished work.

It supports Codex, Claude Code, Antigravity and Antigravity CLI.

> **Release candidate.** Original work is licensed under [Apache 2.0](LICENSE). Third-party materials retain their own terms. See [Sources and rights](THIRD_PARTY.md).

Antigravity users can invoke the custom interview with `design-interview`. The [installation guide](docs/install.md#interview-command-on-antigravity) explains command names for shared installs.

## Quick start

The installer needs Python 3.10 or newer. Use Python 3.11 or newer for the Python examples. The installer uses only the standard library.

| System | Command |
|---|---|
| Linux, macOS or WSL | `python3 install.py` |
| Windows | `py -3 install.py` |

The examples use `python3`. On Windows, replace it with `py -3`.

**Easiest option** — Run the command above from the extracted folder. Choose a host, then enter a bundle name or skill numbers. The picker previews the exact destinations and asks before writing. Choose `all` for Codex, Claude Code and Antigravity on the current system. You can also run `python3 install.py --pick` explicitly.

To preview or automate installation, use the following steps.

1. Extract the release outside the project you want to install into, then open a terminal in the release folder.
2. Preview the install. Replace `codex` with `claude`, `antigravity` or `antigravity-cli` as needed.

   ```sh
   python3 install.py --host codex --dry-run
   ```

3. Install, then verify the files.

   ```sh
   python3 install.py --host codex
   python3 install.py --host codex --check
   ```

4. For frontend work, add the [routing snippet](docs/guide.md#add-the-routing-snippet) to your project instructions. The installer never edits them.
5. Start a new agent session and try a small request.

   > Use frontend-design-orchestrator to fix the spacing in this card. Keep the existing design system.

Install separately inside WSL if your agent runs there. The [install guide](docs/install.md) covers project installs, upgrades and recovery.

## Choose individual skills

List the catalog, then install just the linked workflow you want. These examples install the four core skills and design tokens for all three hosts.

```sh
python3 install.py --list
python3 install.py --host all --only frontend-design-orchestrator design-tokens --dry-run
python3 install.py --host all --only frontend-design-orchestrator design-tokens
python3 install.py --host all --only frontend-design-orchestrator design-tokens --check
```

[Discovery paths and dependency rules](docs/install.md#automatic-discovery) explain what comes with each selection. The installer never needs a username or a plugin cache path.

## Choose a bundle

| Bundle | Best for | Skills |
|---|---|---|
| `practice` | Documentation and Python | `context-discipline`, `knowledge-base-builder`, `arjancodes-python` |
| `delegation` | Explicit multi-model work in Linux or WSL | `smart-delegate-dynamic` |
| `everything` | All 17 skills in Linux or WSL | Full frontend, practice and delegation |
| `full` (default) | New products, redesigns and guided planning | Core plus the nine skills below |
| `core` | Changes to an established product | `frontend-design-orchestrator`, `impeccable`, `design-review`, `ui-ux-scorecard` |

`full` adds `design-brief`, `design-flow`, `design-tokens`, `information-architecture`, `brief-to-tasks`, `designer-frontend-design`, `grill-me`, `grilling` and `ui-ux-pro-max`.

Core works without the optional skills. The router reuses project evidence and asks only about important gaps.

Installing `full` does not make every task heavier. The router loads a skill only when the next step needs it.

```sh
python3 install.py --host claude --bundle core
```

## Beyond frontend work

- **Context discipline** keeps durable decisions separate from working notes and gives each fact one home.
- **Knowledge base builder** organizes project guidance and includes a reporting tool. It carries the shared writing rules so you can install it alone.
- **ArjanCodes Python** requests activation whenever Python files are created, including scripts and tests. It includes worked examples and a source catalog. This independent synthesis has no official affiliation.
- **Smart delegate dynamic** coordinates external model CLIs on explicit request. Read [delegation setup and privacy](docs/install.md#delegation) before use. A worker may send project material to a provider or edit the assigned workspace.

```sh
python3 install.py --host all --bundle practice --dry-run
python3 install.py --host all --bundle practice
python3 install.py --host all --bundle practice --check
```

See [upstream collections](docs/upstream.md) for other independently maintained skills.

## What happens to a frontend request

| You ask for | Typical route |
|---|---|
| A small fix | Inspect the nearby pattern, edit, check the render |
| A substantial feature | Fill planning gaps, build with `impeccable`, run `design-review`, score a major journey |
| A new product or major redesign | Create only missing plans, then build, review and score |
| A readiness check | Go straight to `ui-ux-scorecard` and reuse current evidence |
| The full guided process | Run `design-flow` through its seven phases |

See the [workflow guide](docs/guide.md) for the route map and prompts to copy.

## Provided by your host

- **Rendering tools.** A browser or preview tool is needed for rendered review. Without one, other work continues and the review is reported as incomplete.
- **MagicPath.** This optional plugin is only for MagicPath canvas work. Enable it through your host.

This release does not include the `impeccable` engine. If none is installed, the agent should explain the download and ask before the launcher's first run. You can decline or work offline with the skill's written guidance. See [network use](docs/install.md#network-use).

## Check a change to this package

Run these from the repository root.

```sh
python3 tools/build.py --check
python3 -B -m unittest discover -s tests
```

The first command verifies the manifest. The second runs the tests.

## Reference

- [Install, upgrade and restore](docs/install.md)
- [Workflow guide](docs/guide.md)
- [Machine-readable routes](docs/routes.json)
- [Sources and rights](THIRD_PARTY.md)
- [Release checklist](RELEASE-CHECKLIST.md)
