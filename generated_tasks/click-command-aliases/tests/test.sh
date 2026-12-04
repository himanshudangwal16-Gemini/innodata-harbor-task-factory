#!/bin/bash
set -u

mkdir -p /logs/verifier
cd /app

# 1. Run existing regression test suite
pytest tests -q --no-header
export REGRESSION_EXIT=$?

# 2. Run new feature tests with CTRF report
pytest "/tests/test_feature_command_aliases.py" --ctrf /logs/verifier/ctrf.json -q --no-header
export FEATURE_EXIT=$?

# 3. Compute Harbor reward per specification:
#    - 0.0 if any regression test fails
#    - 1.0 if all feature and regression tests pass
#    - share of passing feature tests otherwise
python3 - << 'PYEOF'
import json
import os
import pathlib

reg_exit = int(os.environ["REGRESSION_EXIT"])
feat_exit = int(os.environ["FEATURE_EXIT"])
ctrf_path = pathlib.Path("/logs/verifier/ctrf.json")
reward_path = pathlib.Path("/logs/verifier/reward.txt")

if reg_exit != 0:
    reward_path.write_text("0.0\n", encoding="utf-8")
elif feat_exit == 0:
    reward_path.write_text("1.0\n", encoding="utf-8")
else:
    reward = 0.0
    if ctrf_path.exists():
        try:
            data = json.loads(ctrf_path.read_text(encoding="utf-8"))
            summary = data.get("results", {}).get("summary", {})
            total = summary.get("tests", 0)
            passed = summary.get("passed", 0)
            if total > 0:
                reward = round(passed / total, 4)
        except Exception:
            reward = 0.0
    reward_path.write_text(f"{reward}\n", encoding="utf-8")
PYEOF
