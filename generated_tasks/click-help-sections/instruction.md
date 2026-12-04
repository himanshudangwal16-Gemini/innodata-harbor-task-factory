# Feature Request: Categorized Help Sections (`Command(..., section=...)`)

## Overview
Add support for grouping subcommands into named sections in `Group` `--help` output using a `section: str | None = None` attribute on `Command`.

## Requirements
1. **`Command` parameter**:
   - Add `section: str | None = None` to `Command.__init__` and store `self.section = section`.
   - Do **not** change `Command.to_info_dict` keys.
2. **Grouped `Group.format_commands` rendering**:
   - When all visible subcommands have `section is None`, render the standard `"Commands"` section identically to existing Click behavior.
   - When one or more visible subcommands specify a `section` string:
     - Group commands by their `section` value, preserving the order in which sections first appear from `self.list_commands(ctx)`.
     - Any commands with `section is None` are placed in the `"Commands"` section (rendered after named sections if named sections exist).
     - Each section is rendered via `with formatter.section(section_name): formatter.write_dl(rows)` using a consistent column `limit` across visible commands.
   - Hidden commands (`cmd.hidden`) must remain excluded and must not create empty sections.
   - Preserve all existing Click tests without regression.
