from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def check_contracts() -> None:
    required = [
        "webmcp_schemas.json",
        "apply_winter_meal.schema.json",
        "book_community_check_in.schema.json",
        "check_local_welfare_notice.schema.json",
        "confirmation_payload.schema.json",
    ]
    for name in required:
        path = ROOT / "contracts" / name
        assert path.exists(), f"Missing contract: {path}"
        json.loads(path.read_text(encoding="utf-8"))


def check_no_secrets() -> None:
    for p in ROOT.rglob("*"):
        if any(part in {".git", "node_modules", ".aws-sam", "__pycache__"} for part in p.parts):
            continue
        if p.is_file() and p.name == ".env":
            raise AssertionError(f"Forbidden .env file found: {p}")


def run_python_suites() -> None:
    for suite in ("agent/tests", "backend/tests", "tests"):
        cmd = [sys.executable, "-m", "unittest", "discover", "-s", str(ROOT / suite), "-v"]
        env = {"PYTHONPATH": str(ROOT), "PATH": "/usr/local/bin:/usr/bin:/bin"}
        res = subprocess.run(cmd, env=env, check=False)
        if res.returncode != 0:
            raise SystemExit(res.returncode)


if __name__ == "__main__":
    check_contracts()
    check_no_secrets()
    run_python_suites()
    print("SMOKE_TEST_PASSED")
