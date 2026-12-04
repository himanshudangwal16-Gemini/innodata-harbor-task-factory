# Innodata AI Hackathon — Track 1: Coding Task Factory (`pallets/click`)

Automated task-generation and validation pipeline producing standardized **Harbor v0.25.x** containerized feature-development task packages from a verified baseline commit of [`pallets/click`](https://github.com/pallets/click).

## Repository & Baseline
- **Target Repository:** `https://github.com/pallets/click`
- **Baseline Commit (`base_commit`):** `08b803cf32ceb2ae6a772c62d5da42757a897d44`
- **Language / Test Runner:** Python 3.12 / `pytest`

## Pipeline Architecture (`task_factory/`)
1. **Repository Analyzer (`task_factory/analyzer.py`)**: Verifies clean Git state, extracts the 40-character `base_commit`, inspects source modules, and collects existing `pytest` node IDs for `tests/pass_to_pass.json`.
2. **Feature Blueprint Engine (`task_factory/blueprints.py`)**: Defines 5 substantively distinct feature-development specifications across different Click subsystems (`types.py`, `core.py`, `testing.py`, `__init__.py`), along with semantic mutation specs.
3. **Harbor v0.25.x Packager (`task_factory/packager.py`)**: Compiles each blueprint in an isolated temporary `git worktree` to generate `solution/patch.diff` and emits all 5 required Harbor components:
   - `instruction.md`
   - `task.toml` (`schema_version = "1.4"`, `environment_mode = "shared"`)
   - `environment/Dockerfile`
   - `solution/solve.sh` + `solution/patch.diff`
   - `tests/test.sh` + `tests/test_feature_*.py` + `tests/fail_to_pass.json` + `tests/pass_to_pass.json`
4. **Automated Validator & Mutation Tester (`task_factory/validator.py`)**:
   - Local Git-worktree validation matrix (`nop` → `0.0`, `oracle` → `1.0`, full regression suite check, and mutation testing).
   - Harbor Docker validation wrapper (`harbor run -p <task_dir> -a nop|oracle ...`).

## Generated Feature-Development Tasks
1. `click-duration-type` — `DurationParamType` (`click.Duration` / `click.DURATION`) parsing human-readable durations (`1h30m`, `500ms`, etc.) with `min_seconds`/`max_seconds` bounds.
2. `click-command-aliases` — `Command(..., aliases=...)` resolution in `Group.get_command`, conflict detection in `Group.add_command`, and alias display in `Group.format_commands`.
3. `click-help-sections` — `Command(..., section=...)` grouping subcommands into ordered named sections in `Group.format_commands`.
4. `click-choice-aliases` — `Choice(..., aliases=...)` mapping shorthand/alternative inputs to canonical choices while preserving metavar and case-sensitivity semantics.
5. `click-runner-json` — `Result.json(stream=...)` and `CliRunner.invoke(..., json_input=...)` testing helpers in `click.testing`.

## Quickstart

```powershell
# 1. Generate all 5 Harbor task packages
.\.venv\Scripts\python.exe -m task_factory generate --repo .\repos\click --out .\generated_tasks

# 2. Run local validation matrix (nop + oracle + full regression + mutation testing)
.\.venv\Scripts\python.exe -m task_factory validate --tasks-dir .\generated_tasks --repo .\repos\click --mutate

# 3. Run Harbor Docker validation (requires Docker Desktop running)
harbor run -p .\generated_tasks\click-duration-type -a nop -k 1 -o .\harbor_runs\click-duration-type\nop --no-delete -y
harbor run -p .\generated_tasks\click-duration-type -a oracle -k 1 -o .\harbor_runs\click-duration-type\oracle --no-delete -y
```
