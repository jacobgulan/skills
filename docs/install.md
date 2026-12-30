# Install, upgrade and restore

Run every command from the root of the extracted release or checkout, where `install.py` and `manifest.json` sit.

| Shell | Command prefix |
|---|---|
| Windows PowerShell or Command Prompt | `py -3 install.py` |
| Linux, macOS or WSL | `python3 install.py` |

The examples use `python3`. On Windows, replace it with `py -3`.

## Before you start

- Keep the release folder outside the project you are installing into.
- Close agent sessions and pause sync tools that use the destination. Do not edit its skills while the installer runs.
- Keep the skills root and its parent folder on the same filesystem. Backups sit beside the skills root and are moved by renaming, so the skills root cannot be a separate mount.

## Check for existing copies

Keep one copy of each skill visible to an agent. Duplicate names can make it load an older version.

Before installing, look for the same skill names in these places.

- The user and project roots in the table below
- `.codex/skills` in your home folder, which may hold earlier Codex installs
- Installed plugins that bundle these skills
- Folders filled by account or settings sync

Choose one source for each host. Move unwanted copies out of the skill roots or disable the plugin that supplies them. The installer does not manage copies outside its destination. If a sync tool owns the destination, update through that tool or stop syncing those skills first.

## Automatic discovery

Choose `--host all` for standard skill folders. [Codex](https://developers.openai.com/codex/skills/) and [Antigravity](https://antigravity.google/docs/skills/?tab=ide) share `~/.agents/skills`. [Claude Code](https://code.claude.com/docs/en/skills) uses `~/.claude/skills`. The installer resolves your home automatically. With `--project DIR`, the same two folders go under the project. No symlinks, plugin registration or configuration edits are needed. Desktop plugin marketplaces are separate and unmanaged.

Antigravity App and CLI also share `~/.gemini/config/skills`, which can override the cross-tool copy. Prefer `--host antigravity` for just those two clients. The CLI-specific option remains available for existing installs. Check warnings about other copies, including older Codex and CLI paths. Verification covers only the selected destinations. Both destinations are checked for conflicts before installation. Each has separate backups and rollback. If the second write fails, the first may already have succeeded. Resolve the problem and re-run the same selection with `--check`.

Run `python3 install.py --pick` to preview and confirm a user install, or `--list` to browse. With `--only NAME [NAME ...]`, selecting any core member includes the four linked core skills so cross-folder references work. Selecting `design-flow` adds its phases, core and the grilling pair. Selecting `grill-me` adds `grilling`. Other named skills install individually. Repeat the same selection for checks and updates. An omitted selection means full. Only `--update` replaces conflicting copies.

### Interview command on Antigravity

Antigravity has a built-in `grill-me` command. With `--host antigravity`, `--host antigravity-cli` or the shared folder of `--host all`, the installer names this collection’s interview skill `design-interview` and updates both routing instructions. Use `design-interview` on Codex when it reads that shared install too. Claude Code and standalone `--host codex` or `--dest` installs keep `grill-me`. Use the catalog name `grill-me` for `--only` throughout.

Use the same host option for updates and verification. Before switching between the two naming schemes, back up the old interview folder outside discovery and update the entire frontend bundle together. If a Dynamic plugin is already enabled, avoid adding a separate copy in the same session.

## Delegation

Run `python3 install.py --host all --bundle delegation` inside Linux or WSL. The shared copy is at `~/.agents/skills/smart-delegate-dynamic` and Claude Code uses `~/.claude/skills/smart-delegate-dynamic`. A Windows-only install cannot run the Linux launcher natively. No desktop bridge or plugin credentials are bundled.

Use Python 3.11 or newer for the complete collection. Install and authenticate the vendor CLIs separately. From the chosen skill folder run `python3 scripts/worker.py doctor`, then check `roles.json` for model availability. The launcher uses the CLI on your PATH. If Astra is unavailable, use a compatible Codex version. The realism writer requires workspace access.

Invoke delegation only when you intend to share the scoped task with the selected providers. Keep credentials and unrelated material outside the working folder. The launcher keeps local briefs, raw logs, results and limited diagnostic traces. Keep its cache private. Read the [launcher guide](../skills/smart-delegate-dynamic/references/launcher.md) for retention, project rules, permissions and limits.

## Pick a destination

| Host option | User root, relative to home | Project root |
|---|---|---|
| `codex` | `.agents/skills` | `.agents/skills` |
| `claude` | `.claude/skills` | `.claude/skills` |
| `antigravity` | `.gemini/config/skills` | `.agents/skills` |
| `antigravity-cli` | `.gemini/antigravity-cli/skills` | `.agents/skills` |

Use a user install for all your projects or a project install for one repository. Avoid having both.

Codex and both Antigravity options share the same project root. One project install there serves all three.

## Install

Preview first, then run the same command without `--dry-run`.

```sh
# User install with the default full bundle
python3 install.py --host codex --dry-run
python3 install.py --host codex

# Project install with the core bundle
python3 install.py --host claude --project path/to/project --bundle core
```

If a selected skill already exists with different contents, the installer reports a conflict and changes nothing. Review it, then use `--update` to back it up and replace it.

Use `--dest` for any other location. It takes the exact skills root and replaces `--host` and `--project`.

```sh
python3 install.py --dest path/to/skills --bundle core
```

### Windows and WSL

Windows and WSL have separate home folders. Install where the agent runs, and run the installer in that same environment. If you use agents in both, install once in each.

## Verify

Repeat your install options with `--check`. Include the same bundle.

```sh
python3 install.py --host claude --project path/to/project --bundle core --check
```

This compares installed files with the SHA-256 hashes in `manifest.json`. It confirms file contents, not that the host has loaded them. Start a new session and ask the agent to list its frontend skills to confirm discovery.

## Upgrade

1. Extract the new release into a new folder, or update your checkout.
2. Preview with `--update --dry-run`.
3. Run the update, then verify.

```sh
python3 install.py --host codex --update --dry-run
python3 install.py --host codex --update
python3 install.py --host codex --check
```

Keep your original bundle and destination options. Local edits to a replaced skill move to the backup and are not merged.

Backups go beside the skills root in `.frontend-skills-backups`. Each update that replaces skills creates one uniquely named folder there, with each old skill inside under its own name. An update to `.agents/skills` therefore uses this layout.

```text
.agents/
|-- skills/
`-- .frontend-skills-backups/
    `-- <unique>/
        `-- impeccable/
```

For project installs, keep that folder out of version control.

## Restore a skill

Recovery is manual. Close agent sessions that use the skill first. These examples restore `impeccable` for a Codex user install. Change the paths for another skill or host, and replace `<unique>` with the backup folder name.

Each example copies the backup into a new work folder, moves the current skill there, then puts the restored copy in place. It stops at the first error and never copies over an existing skill.

Linux, macOS or WSL

```sh
(
  set -eu
  base="$HOME/.agents"
  backup="$base/.frontend-skills-backups/<unique>/impeccable"
  target="$base/skills/impeccable"

  test -f "$backup/SKILL.md"
  test -d "$target"
  work="$(mktemp -d "$base/.skill-restore-XXXXXX")"
  echo "Work folder $work"
  cp -Rp "$backup" "$work/restored"
  mv "$target" "$work/replaced"
  test ! -e "$target"
  mv "$work/restored" "$target"
  echo "Restored $target"
)
```

Windows PowerShell

```powershell
& {
  $ErrorActionPreference = "Stop"
  $base = "$HOME\.agents"
  $backup = "$base\.frontend-skills-backups\<unique>\impeccable"
  $target = "$base\skills\impeccable"

  if (-not (Test-Path -LiteralPath "$backup\SKILL.md")) { throw "Backup not found" }
  if (-not (Test-Path -LiteralPath $target)) { throw "Current skill not found" }
  $work = "$base\.skill-restore-$([guid]::NewGuid())"
  New-Item -ItemType Directory -Path $work | Out-Null
  Write-Output "Work folder $work"
  Copy-Item -LiteralPath $backup -Destination "$work\restored" -Recurse
  Move-Item -LiteralPath $target -Destination "$work\replaced"
  if (Test-Path -LiteralPath $target) { throw "Destination is not empty" }
  Move-Item -LiteralPath "$work\restored" -Destination $target
  Write-Output "Restored $target"
}
```

If you do not see the final `Restored` line, stop and inspect the work folder before trying again. If the current skill was already moved, it is in `replaced`. Your original backup stays where it was. Start a new agent session after a successful restore.

The current release's `--check` will report a restored older skill as different. Use the release it came from to verify it. Delete backups and work folders only after you are satisfied with the result.

## Network use

Installing from local files does not need a network connection.

This package includes the `impeccable` launcher but not its engine. If no matching engine is installed, the first normal launcher call may download the pinned version from [Impeccable's GitHub releases](https://github.com/pbakaus/impeccable/releases). The launcher checks it against the bundled `engine-checksums.txt` and stores it under `.impeccable/bin` in your home folder, or under `bin` in `IMPECCABLE_HOME`.

The skill tells the agent to explain this and get your approval before that first run. You have three choices.

- **Approve** the download.
- **Use your own engine** by setting `IMPECCABLE_BIN` to its path.
- **Decline or stay offline.** The agent skips the launcher, reads project files directly and uses the written playbooks. Live variants, stored critique history and automated detection do not run, and the agent should say so.

Some engine commands can use the network even after installation. The same approval rule applies.

The `ui-ux-pro-max` search script needs Python 3 and works offline.
