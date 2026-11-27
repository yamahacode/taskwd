#!/usr/bin/env python3
"""Run every unittest module independently with a bounded timeout.

The legacy tests contain shared mutable server state, so separate interpreters
give reproducible, complete regression coverage and clear stalled-test reports.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_all(timeout_seconds: int, report: Path) -> int:
    files = sorted((ROOT / "tests").glob("test_*.py"))
    if not files:
        raise RuntimeError("No unittest modules discovered")
    results = []
    for path in files:
        cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", path.name, "-v"]
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            run = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True,
                                 text=True, errors="replace", timeout=timeout_seconds)
            tail = (run.stdout + "\n" + run.stderr)[-3000:]
            match = re.search(r"Ran (\d+) tests? in", tail)
            count = int(match.group(1)) if match else 0
            status = "PASS" if run.returncode == 0 and count > 0 else "FAIL"
            result = {"module": path.name, "status": status, "tests": count,
                      "exit_code": run.returncode, "log_tail": tail if status != "PASS" else ""}
        except subprocess.TimeoutExpired as exc:
            result = {"module": path.name, "status": "TIMEOUT", "tests": 0,
                      "timeout_seconds": timeout_seconds, "log_tail": str(exc)[-1000:]}
        results.append(result)
        print(f"{result['status']:7} {path.name} ({result['tests']} tests)", flush=True)
        if result["status"] != "PASS":
            print(result.get("log_tail", "")[-2000:], flush=True)
    summary = {"modules": len(results), "tests": sum(r["tests"] for r in results),
               "passed_modules": sum(r["status"] == "PASS" for r in results),
               "failed_modules": [r["module"] for r in results if r["status"] != "PASS"],
               "results": results}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}, indent=2), flush=True)
    return 0 if not summary["failed_modules"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--report", type=Path, default=Path("qa/ci_full_regression.json"))
    args = parser.parse_args()
    sys.exit(run_all(args.timeout, args.report))
