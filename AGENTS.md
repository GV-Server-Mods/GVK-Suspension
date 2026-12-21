# GVK_Suspension

The suspensions, wheels and tank tracks of the GV: Deserts of Kharak (GVK) server.

## Agent skills

### Required skills

Load skills with the Skill tool before you read or edit what they cover, in every task, follow-ups included.

Baseline, loaded first for any task here (skip it for typos, README, CI or git housekeeping):
- `se-dev-kharak`: GVK server context, zones, factions, naming and the owner's workflow.

Triggers, loaded only when your task hits them:
- When you work on models (`.blend`, `.mwm`, `.fbx`, `.hkt`, the Blender build scripts in `Source/*/scripts/`), block icons (`Content/Textures/Icons`, the render scripts in `Source/Icons/`) in Icon Studio or Blender, SEUT export or the Blender MCP, load `se-dev-blender`.
- When you read or edit the Python tools (`Source/`), load `python-guidelines`.
- When you write player-facing text (Workshop description, block descriptions, in-game text, release notes), load `elements-of-style`.
- When you edit AGENTS.md or CLAUDE.md, load `writing-for-agents`.

## Design and reference files

Keep design notes, tool data, final renders, icons and reference images up to about 5 MB each in `Docs/design/<item>/`; put bigger sources (`.blend` work files, high-resolution reference sheets, videos) in `C:\Users\blayl\source\reference\GVK_Suspension\<item>\` and link them from the design doc, never only in a session scratchpad. Full rule: `~/.agents/AGENTS.md` §7.
