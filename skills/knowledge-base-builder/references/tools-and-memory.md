# The three tools, the owner's personal standard, and memory

Read this when something works in one tool and not another, when installing the owner's skills, or when deciding whether a note belongs in a tool's memory.

## Where each tool looks

Known in December 2026. **Confirm against the tool's current documentation or the machine itself before acting on it.**

| | Claude Code | Codex | Antigravity |
|---|---|---|---|
| Project instructions | `CLAUDE.md` if one exists in the start folder or above it; otherwise `AGENTS.md` and `.claude/AGENTS.md`, from the start folder upward | `AGENTS.md` from the repository root down to the start folder, read once at start | `AGENTS.md` and `GEMINI.md` from the start folder up to the root |
| A competing file's effect | A `CLAUDE.md` (at the root, in `.claude/`, in a subfolder it works in, or above the project) or `CLAUDE.local.md` is read in place of `AGENTS.md` | `AGENTS.override.md` replaces `AGENTS.md` in that folder; a subfolder's `AGENTS.md` is read only if the session starts at or below it | `GEMINI.md` is loaded beside `AGENTS.md` and may win a conflict |
| Loads a subfolder's instruction file later in the session | Yes, when it works in that folder | No | No |
| Path-scoped rules | `.claude/rules/*.md` with `paths` | None | `.agents/rules/` (`.agent/rules/` in older versions) |
| User-level instructions | `~/.claude/CLAUDE.md` | `~/.codex/AGENTS.md` | under `~/.gemini/` (confirm the exact file on the machine) |
| Lookup tools (MCP servers) set up for a project | `.mcp.json` | `.codex/config.toml`, once the project is trusted | `.agents/mcp_config.json` |
| Project skills | `.claude/skills/` | `.agents/skills/` | `.agents/skills/` |
| User skills | `~/.claude/skills/` | `~/.agents/skills/`, `~/.codex/skills/` | under `~/.gemini/` (confirm which folder the installed version reads) |
| Size limit on instructions | No hard limit; its guidance is about 200 lines | 32 KiB for the whole chain | 24,000 bytes for each rules file |
| Its own memory | On by default; per project, on that machine only | Off by default | No automatic project memory |

A project skill must be copied to each tool's folder; no single one is read by all three.

In a team, ask which other tools people use (GitHub Copilot, Cursor, Windsurf). Each may have instruction files of its own; the check reports the common ones. Ask the canary question in each tool. One that does not load `AGENTS.md` keeps its own file, with the single line `Read AGENTS.md and follow it.`

## The owner's personal standard

Keep a maintained copy of your skills and user-level instructions in a folder you control. Use each tool’s discovery locations for the installed copies.

- **The user-level file** is loaded in every project. Keep it under 2,000 bytes and limited to how the owner likes to work. It carries the memory rule: "Facts about a project go in that project's repository, never in your memory. When I correct you, fix the wrong note at once." Cloud sessions and other machines never see it, so a rule that must hold in a project is written in that project.
- **Install by copying,** not by symbolic links, which break between Windows and Linux. A skill that a tool syncs from the owner's account is updated in the account.
- **Compare after every copy and at each review.** `scripts/compare.py` names each installed file that differs from the source, and each project's script versions and check result. It never writes; `--help` shows how to list the folders.

## Memory

Each tool's notes between sessions are private to that tool and that machine, so:

- **Anything every tool needs lives in the repository.** A project fact that turns up in memory moves to the page or plan that owns it, and the note is deleted.
- **A tool's memory holds two things only:** how the owner likes to work, and notes about a tool or a machine that name something checkable, such as which Python command works in a given shell. No log, and no open items.
- **Check a note before using it.** If the thing it names is gone, so is the note.
