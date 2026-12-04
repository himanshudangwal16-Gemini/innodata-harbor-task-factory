import click
from click.testing import CliRunner


def test_help_sections_grouping():
    @click.group()
    def cli():
        pass

    @cli.command(section="Database")
    def migrate():
        """Run DB migrations."""

    @cli.command(section="Database")
    def seed():
        """Seed DB data."""

    @cli.command(section="Auth")
    def login():
        """Log in user."""

    @cli.command()
    def version():
        """Show version."""

    @cli.command(section="Secret", hidden=True)
    def hidden_cmd():
        """Should not appear."""

    runner = CliRunner()
    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    out = res.output
    assert "Auth:" in out
    assert "Database:" in out
    assert "Commands:" in out
    assert "Secret:" not in out
    assert out.index("Auth:") < out.index("Database:") < out.index("Commands:")
