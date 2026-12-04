import pytest
import click
from click.testing import CliRunner


def test_command_aliases_invocation_and_help():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["d", "dep"])
    @click.argument("target")
    def deploy(target):
        """Deploy to target."""
        click.echo(f"deploying:{target}")

    @cli.command()
    def status():
        """Show status."""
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
