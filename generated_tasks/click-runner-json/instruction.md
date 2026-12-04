# Feature Request: JSON Testing Helpers in `click.testing`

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
