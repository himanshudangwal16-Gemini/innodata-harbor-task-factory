import pytest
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
