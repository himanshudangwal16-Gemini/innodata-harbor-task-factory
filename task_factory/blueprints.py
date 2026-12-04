"""Feature blueprints for automated Harbor task generation on pallets/click."""

from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class FileEdit:
    """A single deterministic text replacement in a repository file."""

    rel_path: str
    target: str
    replacement: str


@dataclasses.dataclass(frozen=True)
class MutationSpec:
    """A deliberate semantic mutation to verify feature test suite sensitivity."""

    description: str
    rel_path: str
    target: str
    replacement: str


@dataclasses.dataclass(frozen=True)
class FeatureBlueprint:
    """Declarative specification for a single feature-development task."""

    task_id: str
    title: str
    category: str
    difficulty: str
    instruction_md: str
    edits: list[FileEdit]
    feature_test_filename: str
    feature_test_code: str
    mutations: list[MutationSpec]


CLICK_BLUEPRINTS: list[FeatureBlueprint] = [
    FeatureBlueprint(
        task_id="click-duration-type",
        title="Add DurationParamType (click.Duration / click.DURATION)",
        category="feature-development",
        difficulty="medium",
        instruction_md="""# Feature Request: `DurationParamType` (`click.Duration` / `click.DURATION`)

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
""",
        edits=[
            FileEdit(
                rel_path="src/click/types.py",
                target="""from datetime import datetime""",
                replacement="""import re
from datetime import datetime
from datetime import timedelta""",
            ),
            FileEdit(
                rel_path="src/click/types.py",
                target="""#: A UUID parameter.
UUID: t.Final[UUIDParameterType] = UUIDParameterType()""",
                replacement="""class DurationParamType(ParamType[t.Any]):
    \"\"\"Parses human-readable duration strings (e.g. ``'30s'``, ``'1h30m'``,
    ``'500ms'``) or numeric seconds into :class:`datetime.timedelta` objects
    (or ``float`` seconds when ``as_seconds=True``).
    \"\"\"

    name = "duration"

    _UNIT_SECONDS: t.ClassVar[dict[str, float]] = {
        "ms": 0.001,
        "s": 1.0,
        "m": 60.0,
        "h": 3600.0,
        "d": 86400.0,
        "w": 604800.0,
    }
    _TOKEN_RE: t.ClassVar[re.Pattern[str]] = re.compile(
        r"(\\d+(?:\\.\\d+)?)\\s*(ms|s|m|h|d|w)", re.IGNORECASE
    )

    def __init__(
        self,
        *,
        as_seconds: bool = False,
        min_seconds: float | None = None,
        max_seconds: float | None = None,
    ) -> None:
        if (
            min_seconds is not None
            and max_seconds is not None
            and min_seconds > max_seconds
        ):
            raise ValueError("'min_seconds' cannot be greater than 'max_seconds'.")
        self.as_seconds = as_seconds
        self.min_seconds = min_seconds
        self.max_seconds = max_seconds

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> timedelta | float:
        if isinstance(value, timedelta):
            total_seconds = value.total_seconds()
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            total_seconds = float(value)
        elif isinstance(value, str):
            text = value.strip()
            if not text:
                self.fail(f"{value!r} is not a valid duration.", param, ctx)
            try:
                total_seconds = float(text)
            except ValueError:
                pos = 0
                total_seconds = 0.0
                matched = False
                for match in self._TOKEN_RE.finditer(text):
                    between = text[pos : match.start()]
                    if between.strip():
                        self.fail(f"{value!r} is not a valid duration.", param, ctx)
                    amount = float(match.group(1))
                    unit = match.group(2).lower()
                    total_seconds += amount * self._UNIT_SECONDS[unit]
                    pos = match.end()
                    matched = True
                if not matched or text[pos:].strip():
                    self.fail(f"{value!r} is not a valid duration.", param, ctx)
        else:
            self.fail(f"{value!r} is not a valid duration.", param, ctx)

        if total_seconds < 0:
            self.fail(
                f"Duration {value!r} must not be negative.",
                param,
                ctx,
            )

        if self.min_seconds is not None and total_seconds < self.min_seconds:
            self.fail(
                f"Duration {total_seconds:g}s is smaller than minimum {self.min_seconds:g}s.",
                param,
                ctx,
            )

        if self.max_seconds is not None and total_seconds > self.max_seconds:
            self.fail(
                f"Duration {total_seconds:g}s is larger than maximum {self.max_seconds:g}s.",
                param,
                ctx,
            )

        if self.as_seconds:
            return total_seconds
        return timedelta(seconds=total_seconds)

    def __repr__(self) -> str:
        return "DURATION"


Duration = DurationParamType

#: A UUID parameter.
UUID: t.Final[UUIDParameterType] = UUIDParameterType()

#: A duration parameter.
DURATION: t.Final[DurationParamType] = DurationParamType()""",
            ),
            FileEdit(
                rel_path="src/click/__init__.py",
                target="""from .types import DateTime as DateTime""",
                replacement="""from .types import DURATION as DURATION
from .types import DateTime as DateTime
from .types import Duration as Duration""",
            ),
        ],
        feature_test_filename="test_feature_duration_type.py",
        feature_test_code="""from datetime import timedelta
import pytest
import click
from click.testing import CliRunner


def test_duration_basic_units():
    @click.command()
    @click.option("--timeout", type=click.DURATION)
    def cmd(timeout):
        click.echo(f"{timeout.total_seconds()}")

    runner = CliRunner()
    for raw, expected in [
        ("30s", 30.0),
        ("5m", 300.0),
        ("2h", 7200.0),
        ("1d", 86400.0),
        ("1w", 604800.0),
        ("500ms", 0.5),
        ("1h30m15s", 5415.0),
        ("2d 4h 500ms", 187200.5),
        ("12.5", 12.5),
    ]:
        res = runner.invoke(cmd, ["--timeout", raw])
        assert res.exit_code == 0, res.output
        assert float(res.output.strip()) == pytest.approx(expected)


def test_duration_as_seconds_and_passthrough():
    param_type = click.Duration(as_seconds=True)
    assert param_type.convert("2m30s", None, None) == pytest.approx(150.0)
    assert param_type.convert(timedelta(minutes=3), None, None) == pytest.approx(180.0)
    assert click.DURATION.convert(timedelta(seconds=42), None, None) == timedelta(seconds=42)


def test_duration_bounds_and_validation():
    with pytest.raises(ValueError):
        click.Duration(min_seconds=10, max_seconds=5)

    bounded = click.Duration(min_seconds=5, max_seconds=60)
    assert bounded.convert("10s", None, None) == timedelta(seconds=10)

    with pytest.raises(click.BadParameter, match="minimum"):
        bounded.convert("2s", None, None)

    with pytest.raises(click.BadParameter, match="maximum"):
        bounded.convert("2m", None, None)

    for bad in ["", "   ", "-5s", "10x", "1h bogus 5m", "abc"]:
        with pytest.raises(click.BadParameter):
            click.DURATION.convert(bad, None, None)
""",
        mutations=[
            MutationSpec(
                description="Break compound duration accumulation (overwrite instead of +=)",
                rel_path="src/click/types.py",
                target="total_seconds += amount * self._UNIT_SECONDS[unit]",
                replacement="total_seconds = amount * self._UNIT_SECONDS[unit]",
            ),
            MutationSpec(
                description="Disable min_seconds bound check",
                rel_path="src/click/types.py",
                target="if self.min_seconds is not None and total_seconds < self.min_seconds:",
                replacement="if False and self.min_seconds is not None and total_seconds < self.min_seconds:",
            ),
        ],
    ),
    FeatureBlueprint(
        task_id="click-command-aliases",
        title="Add Command Aliases Support to Command and Group",
        category="feature-development",
        difficulty="medium",
        instruction_md="""# Feature Request: Command Aliases (`Command(..., aliases=...)` and `Group` resolution)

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
""",
        edits=[
            FileEdit(
                rel_path="src/click/core.py",
                target="""    no_args_is_help: bool
    hidden: bool
    deprecated: bool | str

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
    ) -> None:""",
                replacement="""    no_args_is_help: bool
    hidden: bool
    deprecated: bool | str
    aliases: tuple[str, ...]

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
        aliases: cabc.Sequence[str] | None = None,
    ) -> None:""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated""",
                replacement="""        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated
        self.aliases = tuple(aliases) if aliases else ()""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""    def add_command(self, cmd: Command, name: str | None = None) -> None:
        \"\"\"Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        \"\"\"
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd""",
                replacement="""    def add_command(self, cmd: Command, name: str | None = None) -> None:
        \"\"\"Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        \"\"\"
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        if not hasattr(self, "_aliases"):
            self._aliases: dict[str, str] = {}
        if name in self._aliases:
            raise ValueError(
                f"Command name {name!r} conflicts with an existing alias."
            )
        for alias in getattr(cmd, "aliases", ()):
            if alias == name:
                raise ValueError(
                    f"Alias {alias!r} cannot be the same as command name {name!r}."
                )
            if alias in self.commands or alias in self._aliases:
                raise ValueError(f"Alias {alias!r} is already registered.")
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd
        for alias in getattr(cmd, "aliases", ()):
            self._aliases[alias] = name""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        \"\"\"Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        \"\"\"
        return self.commands.get(cmd_name)""",
                replacement="""    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        \"\"\"Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        \"\"\"
        cmd = self.commands.get(cmd_name)
        if cmd is not None:
            return cmd
        aliases = getattr(self, "_aliases", None)
        if aliases and cmd_name in aliases:
            return self.commands.get(aliases[cmd_name])
        return None""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""        # allow for 3 times the default spacing
        if len(commands):
            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)

            rows = []
            for subcommand, cmd in commands:
                help = cmd.get_short_help_str(limit)
                rows.append((subcommand, help))""",
                replacement="""        # allow for 3 times the default spacing
        if len(commands):
            display_names = [
                f"{subcommand} ({', '.join(cmd.aliases)})"
                if getattr(cmd, "aliases", ())
                else subcommand
                for subcommand, cmd in commands
            ]
            limit = formatter.width - 6 - max(len(name) for name in display_names)

            rows = []
            for display_name, (_sub, cmd) in zip(display_names, commands, strict=True):
                help = cmd.get_short_help_str(limit)
                rows.append((display_name, help))""",
            ),
        ],
        feature_test_filename="test_feature_command_aliases.py",
        feature_test_code="""import pytest
import click
from click.testing import CliRunner


def test_command_aliases_invocation_and_help():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["d", "dep"])
    @click.argument("target")
    def deploy(target):
        \"\"\"Deploy to target.\"\"\"
        click.echo(f"deploying:{target}")

    @cli.command()
    def status():
        \"\"\"Show status.\"\"\"
        click.echo("ok")

    runner = CliRunner()
    for name in ("deploy", "d", "dep"):
        res = runner.invoke(cli, [name, "prod"])
        assert res.exit_code == 0
        assert res.output.strip() == "deploying:prod"

    help_res = runner.invoke(cli, ["--help"])
    assert help_res.exit_code == 0
    assert "deploy (d, dep)" in help_res.output
    assert "status" in help_res.output

    with click.Context(cli) as ctx:
        assert cli.list_commands(ctx) == ["deploy", "status"]


def test_command_aliases_conflicts():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["b"])
    def alpha():
        pass

    with pytest.raises(ValueError, match="already registered"):
        @cli.command(aliases=["b"])
        def beta():
            pass

    with pytest.raises(ValueError, match="cannot be the same"):
        @cli.command(aliases=["gamma"])
        def gamma():
            pass

    with pytest.raises(ValueError, match="conflicts with an existing alias"):
        @cli.command(name="b")
        def b_cmd():
            pass
""",
        mutations=[
            MutationSpec(
                description="Disable alias lookup in Group.get_command",
                rel_path="src/click/core.py",
                target="if aliases and cmd_name in aliases:",
                replacement="if False and aliases and cmd_name in aliases:",
            ),
            MutationSpec(
                description="Disable alias display in Group.format_commands",
                rel_path="src/click/core.py",
                target='if getattr(cmd, "aliases", ())',
                replacement="if False",
            ),
        ],
    ),
    FeatureBlueprint(
        task_id="click-help-sections",
        title="Add Categorized Help Sections for Group Commands",
        category="feature-development",
        difficulty="medium",
        instruction_md="""# Feature Request: Categorized Help Sections (`Command(..., section=...)`)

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
""",
        edits=[
            FileEdit(
                rel_path="src/click/core.py",
                target="""    no_args_is_help: bool
    hidden: bool
    deprecated: bool | str

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
    ) -> None:""",
                replacement="""    no_args_is_help: bool
    hidden: bool
    deprecated: bool | str
    section: str | None

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
        section: str | None = None,
    ) -> None:""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated""",
                replacement="""        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated
        self.section = section""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""        # allow for 3 times the default spacing
        if len(commands):
            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)

            rows = []
            for subcommand, cmd in commands:
                help = cmd.get_short_help_str(limit)
                rows.append((subcommand, help))

            if rows:
                with formatter.section(_("Commands")):
                    formatter.write_dl(rows)""",
                replacement="""        # allow for 3 times the default spacing
        if len(commands):
            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)

            named_sections: dict[str, list[tuple[str, str]]] = {}
            default_rows: list[tuple[str, str]] = []
            for subcommand, cmd in commands:
                help = cmd.get_short_help_str(limit)
                cmd_section = getattr(cmd, "section", None)
                if cmd_section is not None:
                    named_sections.setdefault(cmd_section, []).append((subcommand, help))
                else:
                    default_rows.append((subcommand, help))

            for section_name, rows in named_sections.items():
                if rows:
                    with formatter.section(section_name):
                        formatter.write_dl(rows)

            if default_rows:
                with formatter.section(_("Commands")):
                    formatter.write_dl(default_rows)""",
            ),
        ],
        feature_test_filename="test_feature_help_sections.py",
        feature_test_code="""import click
from click.testing import CliRunner


def test_help_sections_grouping():
    @click.group()
    def cli():
        pass

    @cli.command(section="Database")
    def migrate():
        \"\"\"Run DB migrations.\"\"\"

    @cli.command(section="Database")
    def seed():
        \"\"\"Seed DB data.\"\"\"

    @cli.command(section="Auth")
    def login():
        \"\"\"Log in user.\"\"\"

    @cli.command()
    def version():
        \"\"\"Show version.\"\"\"

    @cli.command(section="Secret", hidden=True)
    def hidden_cmd():
        \"\"\"Should not appear.\"\"\"

    runner = CliRunner()
    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    out = res.output
    assert "Auth:" in out
    assert "Database:" in out
    assert "Commands:" in out
    assert "Secret:" not in out
    assert out.index("Auth:") < out.index("Database:") < out.index("Commands:")
""",
        mutations=[
            MutationSpec(
                description="Ignore command.section and dump everything into Commands",
                rel_path="src/click/core.py",
                target='cmd_section = getattr(cmd, "section", None)',
                replacement="cmd_section = None",
            ),
        ],
    ),
    FeatureBlueprint(
        task_id="click-choice-aliases",
        title="Add Choice Aliases Mapping to click.Choice",
        category="feature-development",
        difficulty="medium",
        instruction_md="""# Feature Request: `Choice(..., aliases=...)` Support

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
""",
        edits=[
            FileEdit(
                rel_path="src/click/types.py",
                target="""    choices: tuple[_ValueT_co, ...]
    case_sensitive: bool

    def __init__(
        self, choices: cabc.Iterable[_ValueT_co], case_sensitive: bool = True
    ) -> None:
        self.choices = tuple(choices)
        self.case_sensitive = case_sensitive""",
                replacement="""    choices: tuple[_ValueT_co, ...]
    case_sensitive: bool
    aliases: dict[str, _ValueT_co]

    def __init__(
        self,
        choices: cabc.Iterable[_ValueT_co],
        case_sensitive: bool = True,
        aliases: cabc.Mapping[str, _ValueT_co] | None = None,
    ) -> None:
        self.choices = tuple(choices)
        self.case_sensitive = case_sensitive
        self.aliases = dict(aliases) if aliases is not None else {}
        for alias, target in self.aliases.items():
            if target not in self.choices:
                raise ValueError(
                    f"Alias {alias!r} maps to {target!r}, which is not in choices."
                )""",
            ),
            FileEdit(
                rel_path="src/click/types.py",
                target="""        try:
            return next(
                original
                for original, normalized in normalized_mapping.items()
                if normalized == normed_value
            )
        except StopIteration:
            self.fail(
                self.get_invalid_choice_message(value=value, ctx=ctx),
                param=param,
                ctx=ctx,
            )""",
                replacement="""        for original, normalized in normalized_mapping.items():
            if normalized == normed_value:
                return original

        for alias, target in self.aliases.items():
            if self.normalize_choice(choice=alias, ctx=ctx) == normed_value:
                return target

        self.fail(
            self.get_invalid_choice_message(value=value, ctx=ctx),
            param=param,
            ctx=ctx,
        )""",
            ),
        ],
        feature_test_filename="test_feature_choice_aliases.py",
        feature_test_code="""import pytest
import click
from click.testing import CliRunner


def test_choice_aliases_resolution():
    choice = click.Choice(
        ["javascript", "typescript", "python"],
        case_sensitive=False,
        aliases={"js": "javascript", "ts": "typescript", "py": "python"},
    )
    assert choice.convert("js", None, None) == "javascript"
    assert choice.convert("TS", None, None) == "typescript"
    assert choice.convert("python", None, None) == "python"

    @click.command()
    @click.option("--lang", type=choice)
    def cmd(lang):
        click.echo(lang)

    runner = CliRunner()
    res = runner.invoke(cmd, ["--lang", "py"])
    assert res.exit_code == 0
    assert res.output.strip() == "python"

    help_res = runner.invoke(cmd, ["--help"])
    assert "[javascript|typescript|python]" in help_res.output


def test_choice_aliases_case_sensitive_and_validation():
    cs_choice = click.Choice(
        ["json", "yaml"],
        case_sensitive=True,
        aliases={"yml": "yaml"},
    )
    assert cs_choice.convert("yml", None, None) == "yaml"
    with pytest.raises(click.BadParameter):
        cs_choice.convert("YML", None, None)

    with pytest.raises(ValueError, match="not in choices"):
        click.Choice(["a", "b"], aliases={"x": "c"})
""",
        mutations=[
            MutationSpec(
                description="Skip alias lookup in Choice.convert",
                rel_path="src/click/types.py",
                target="for alias, target in self.aliases.items():",
                replacement="for alias, target in ():",
            ),
        ],
    ),
    FeatureBlueprint(
        task_id="click-runner-json",
        title="Add Result.json() and CliRunner.invoke(json_input=...) Helpers",
        category="feature-development",
        difficulty="easy",
        instruction_md="""# Feature Request: JSON Testing Helpers in `click.testing`

## Overview
Add ergonomic JSON input and output helpers to `click.testing.Result` and `click.testing.CliRunner`.

## Requirements
1. **`Result.json(self, *, stream: t.Literal["stdout", "stderr", "output"] = "stdout") -> t.Any`**:
   - Parses the selected stream (`self.stdout`, `self.stderr`, or `self.output`) using `json.loads(...)`.
   - Raises `ValueError` if `stream` is not one of `"stdout"`, `"stderr"`, `"output"`.
   - Raises `ValueError` (wrapping `json.JSONDecodeError`) with a clear message when the stream is empty or contains invalid JSON.
2. **`CliRunner.invoke(..., json_input: t.Any = _UNSET)` (or `None` sentinel)**:
   - Add an optional `json_input` parameter to `CliRunner.invoke`.
   - When `json_input` is provided (not omitted sentinel) and `input` is `None`, serialize `json_input` with `json.dumps(json_input)` and pass it as `input` to `isolation(...)`.
   - If both `input` and `json_input` are provided (neither is omitted/`None`), raise `TypeError("Cannot specify both 'input' and 'json_input'.")`.
   - Note: Passing `json_input=None` explicitly must serialize `"null"` to stdin!
   - Preserve all existing Click tests without regression.
""",
        edits=[
            FileEdit(
                rel_path="src/click/testing.py",
                target="""import contextlib
import io""",
                replacement="""import contextlib
import io
import json""",
            ),
            FileEdit(
                rel_path="src/click/testing.py",
                target="""    def __repr__(self) -> str:
        exc_str = repr(self.exception) if self.exception else "okay"
        return f"<{type(self).__name__} {exc_str}>"
""",
                replacement="""    def json(
        self, *, stream: t.Literal["stdout", "stderr", "output"] = "stdout"
    ) -> t.Any:
        \"\"\"Parse the captured output stream as JSON.\"\"\"
        if stream == "stdout":
            raw = self.stdout
        elif stream == "stderr":
            raw = self.stderr
        elif stream == "output":
            raw = self.output
        else:
            raise ValueError(
                f"Invalid stream {stream!r}. Choose from 'stdout', 'stderr', or 'output'."
            )
        if not raw.strip():
            raise ValueError(f"Cannot parse JSON from empty {stream} stream.")
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {stream} stream: {exc}") from exc

    def __repr__(self) -> str:
        exc_str = repr(self.exception) if self.exception else "okay"
        return f"<{type(self).__name__} {exc_str}>"
""",
            ),
            FileEdit(
                rel_path="src/click/testing.py",
                target="""    def invoke(
        self,
        cli: Command,
        args: str | cabc.Sequence[str] | None = None,
        input: str | bytes | t.IO[t.Any] | None = None,
        env: cabc.Mapping[str, str | None] | None = None,
        catch_exceptions: bool | None = None,
        color: bool = False,
        context_settings: cabc.Mapping[str, t.Any] | None = None,
        **extra: t.Any,
    ) -> Result:""",
                replacement="""    _UNSET: t.ClassVar[object] = object()

    def invoke(
        self,
        cli: Command,
        args: str | cabc.Sequence[str] | None = None,
        input: str | bytes | t.IO[t.Any] | None = None,
        env: cabc.Mapping[str, str | None] | None = None,
        catch_exceptions: bool | None = None,
        color: bool = False,
        context_settings: cabc.Mapping[str, t.Any] | None = None,
        json_input: t.Any = _UNSET,
        **extra: t.Any,
    ) -> Result:""",
            ),
            FileEdit(
                rel_path="src/click/testing.py",
                target="""        if catch_exceptions is None:
            catch_exceptions = self.catch_exceptions""",
                replacement="""        if json_input is not self._UNSET:
            if input is not None:
                raise TypeError("Cannot specify both 'input' and 'json_input'.")
            input = json.dumps(json_input)

        if catch_exceptions is None:
            catch_exceptions = self.catch_exceptions""",
            ),
        ],
        feature_test_filename="test_feature_runner_json.py",
        feature_test_code="""import json
import sys
import pytest
import click
from click.testing import CliRunner


def test_runner_json_input_and_result_json():
    @click.command()
    def echo_json():
        data = json.load(sys.stdin)
        click.echo(json.dumps({"received": data, "ok": True}))

    runner = CliRunner()
    res = runner.invoke(echo_json, json_input={"items": [1, 2], "name": "click"})
    assert res.exit_code == 0
    assert res.json() == {"received": {"items": [1, 2], "name": "click"}, "ok": True}

    res_null = runner.invoke(echo_json, json_input=None)
    assert res_null.exit_code == 0
    assert res_null.json() == {"received": None, "ok": True}


def test_result_json_streams_and_errors():
    @click.command()
    def err_json():
        click.echo('{"error": "boom"}', err=True)

    runner = CliRunner()
    res = runner.invoke(err_json)
    assert res.json(stream="stderr") == {"error": "boom"}
    assert res.json(stream="output") == {"error": "boom"}

    with pytest.raises(ValueError, match="empty stdout"):
        res.json(stream="stdout")

    with pytest.raises(ValueError, match="Invalid stream"):
        res.json(stream="invalid")  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="Cannot specify both"):
        runner.invoke(err_json, input="x", json_input={"a": 1})
""",
        mutations=[
            MutationSpec(
                description="Break json_input serialization in CliRunner.invoke",
                rel_path="src/click/testing.py",
                target="input = json.dumps(json_input)",
                replacement="input = str(json_input)",
            ),
            MutationSpec(
                description="Allow invalid stream name in Result.json",
                rel_path="src/click/testing.py",
                target='raise ValueError(',
                replacement='raw = "" #',
            ),
        ],
    ),
]
