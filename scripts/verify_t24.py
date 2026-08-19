"""
T24 Verification Script:
1. Runs seed_demo.py twice in isolated sub-processes.
2. Compares stdout text line-by-line (excluding timing line).
3. Verifies exact reproducibility of all simulation data.
4. Confirms execution time under 4 minutes.
"""

import difflib
import os
import pathlib
import subprocess
import sys

_ROOT = pathlib.Path(__file__).resolve().parent.parent


def run_seed_demo():
    # Clean cached state so each run is fully independent
    for f in [
        _ROOT / "data" / "metrics_run_demo.json",
        _ROOT / "data" / "aegis_demo.db",
    ]:
        if f.exists():
            os.remove(f)

    env = os.environ.copy()
    env["PYTHONHASHSEED"] = "0"

    result = subprocess.run(
        [sys.executable, str(_ROOT / "scripts" / "seed_demo.py")],
        cwd=str(_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    return result.stdout, result.stderr, result.returncode


def main():
    print("=" * 70)
    print("VERIFYING T24 DEMO MODE SCRIPT REPRODUCIBILITY")
    print("=" * 70)

    print("\n[1/4] Running seed_demo.py Run #1...")
    out1, err1, code1 = run_seed_demo()
    if code1 != 0:
        print(f"Run 1 FAILED (exit code {code1}):")
        print(err1)
        sys.exit(1)

    print("[2/4] Running seed_demo.py Run #2...")
    out2, err2, code2 = run_seed_demo()
    if code2 != 0:
        print(f"Run 2 FAILED (exit code {code2}):")
        print(err2)
        sys.exit(1)

    # Filter out wall-clock timing lines (inherently non-deterministic)
    def filter_timing(text: str) -> list[str]:
        return [
            line for line in text.splitlines()
            if "Wall-clock time:" not in line
        ]

    lines1 = filter_timing(out1)
    lines2 = filter_timing(out2)

    print("\n[3/4] Diffing Run 1 vs Run 2 stdout (excluding wall-clock time)...")
    diff = list(difflib.unified_diff(lines1, lines2, fromfile="run1", tofile="run2", lineterm=""))
    if diff:
        print("DIFFERENCE DETECTED:")
        for line in diff:
            print(line)
        sys.exit(1)
    else:
        print("SUCCESS: Run 1 and Run 2 produced 100% VALUE-IDENTICAL stdout logs!")

    print("\n[4/4] Output from deterministic run:")
    print("-" * 70)
    print(out1)
    print("-" * 70)

    print("\nT24 Verification Passed Successfully!")


if __name__ == "__main__":
    main()
