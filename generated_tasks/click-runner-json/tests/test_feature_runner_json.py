import json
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
