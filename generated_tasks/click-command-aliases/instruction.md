# Feature Request: Command Aliases (`Command(..., aliases=...)` and `Group` resolution)

## Overview
Add native support for command aliases in `click.Command` and `click.Group` so subcommands can be invoked by short names or alternative names while displaying their aliases in group `--help` output.

## Requirements
1. **`Command` parameter**:
   - Add `aliases: cabc.Sequence[str] | None = None` to `Command.__init__`.
   - Store `self.aliases: tuple[str, ...] = tuple(aliases) if aliases else ()`.
   - Do **not** alter `Command.to_info_dict` keys so existing info-dict tests remain compatible.
2. **`Group` registration & conflict detection**:
   - In `Group.add_command(cmd, name=None)`, register aliases for lookup without adding duplicate entries to `self.commands`.
   - Raise `ValueError` if an alias collides with an existing command name or another registered alias (or if a command's alias equals its own primary name).
   - Ensure `@group.command(aliases=[...])` and `@group.group(aliases=[...])` forward `aliases` cleanly.
3. **Resolution & Help Output**:
   - `Group.get_command(ctx, cmd_name)` must resolve both primary command names and registered aliases, returning the target `Command` instance.
   - `Group.list_commands(ctx)` must continue returning only primary command names (not aliases).
   - `Group.format_commands(ctx, formatter)` must display aliases next to the command name as `<name> (<alias1>, <alias2>)` when a command has aliases, and adjust column alignment width accordingly.
   - Preserve all existing Click tests without regression.
