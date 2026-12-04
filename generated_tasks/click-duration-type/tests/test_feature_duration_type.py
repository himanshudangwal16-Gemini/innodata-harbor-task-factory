from datetime import timedelta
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
