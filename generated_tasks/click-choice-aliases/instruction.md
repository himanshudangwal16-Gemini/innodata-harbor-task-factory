# Feature Request: `Choice(..., aliases=...)` Support

## Overview
Extend `click.Choice` to accept an optional `aliases: cabc.Mapping[str, _ValueT_co] | None = None` mapping so alternative or shorthand inputs resolve to canonical choice values.

## Requirements
1. **Constructor & Validation**:
   - Add `aliases: cabc.Mapping[str, _ValueT_co] | None = None` to `Choice.__init__`.
   - Store `self.aliases = dict(aliases) if aliases is not None else {}`.
   - Validate that every target value in `self.aliases.values()` is present in `self.choices`; if not, raise `ValueError`.
2. **Conversion & Normalization**:
   - `Choice.convert(value, param, ctx)` must check canonical choices first, and if not matched, check normalized alias keys (respecting `self.case_sensitive` and `ctx.token_normalize_func` via `self.normalize_choice`).
   - When an alias matches, `convert()` must return the canonical target choice from `self.choices`.
3. **Metavar & Completion**:
   - `get_metavar` and `get_invalid_choice_message` continue showing canonical choices (not polluting metavars with aliases).
   - `to_info_dict` should remain backward-compatible with existing tests.
   - Preserve all existing Click tests without regression.
