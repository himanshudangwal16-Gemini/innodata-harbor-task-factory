# Feature Request: `DurationParamType` (`click.Duration` / `click.DURATION`)

## Overview
Add a new parameter type `DurationParamType` (exported as `click.Duration` and `click.types.DurationParamType`, along with a default singleton `click.DURATION` and `click.types.DURATION`) that parses human-readable duration strings into `datetime.timedelta` objects (or `float` seconds when configured).

## Requirements
1. **Class & Exports**:
   - Define `DurationParamType(ParamType[datetime.timedelta | float])` in `src/click/types.py` with `name = "duration"`.
   - Export `Duration = DurationParamType` and `DURATION = DurationParamType()` from `click.types` and `click` (`src/click/__init__.py`).
2. **Constructor Parameters**:
   - `as_seconds: bool = False`: When `False` (default), `convert()` returns a `datetime.timedelta`. When `True`, `convert()` returns `float` total seconds.
   - `min_seconds: float | None = None`: Optional inclusive minimum duration in seconds.
   - `max_seconds: float | None = None`: Optional inclusive maximum duration in seconds.
   - If `min_seconds is not None and max_seconds is not None and min_seconds > max_seconds`, raise `ValueError`.
3. **Accepted Input Formats**:
   - Pass-through: If `value` is already a `datetime.timedelta`, accept it (still enforcing `min_seconds`/`max_seconds` bounds).
   - Numeric values (`int`, `float`, or numeric string like `"12"`, `"1.5"`): Interpret as seconds.
   - Unit-suffixed strings (case-insensitive, optional whitespace around/between tokens):
     - `ms`: milliseconds (`0.001` seconds)
     - `s`: seconds (`1` second)
     - `m`: minutes (`60` seconds)
     - `h`: hours (`3600` seconds)
     - `d`: days (`86400` seconds)
     - `w`: weeks (`604800` seconds)
   - Compound durations such as `"1h30m"`, `"2d 4h 15m 500ms"`, `"1.5h"`.
4. **Validation & Errors**:
   - Reject empty strings, negative durations, unknown units, or malformed strings via `self.fail(...)` (raising `click.BadParameter`).
   - Reject values below `min_seconds` or above `max_seconds` via `self.fail(...)` with a clear message mentioning the bound.
   - Preserve all existing Click tests without regression.
