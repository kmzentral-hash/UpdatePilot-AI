"""Reproducible release quality gate."""

import json
import subprocess
import sys
from datetime import UTC, datetime
from importlib.metadata import distributions
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports" / "release"
QUALITY = ROOT / ".venv-quality" / "Scripts" / "python.exe"
RUNTIME = Path(sys.executable)

REPORTS.mkdir(parents=True, exist_ok=True)

results = {}


def check(name, executable, arguments):
    print(f"\n=== {name} ===", flush=True)

    try:
        process = subprocess.run(
            [str(executable), *arguments],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
            check=False,
            shell=False,
        )

        output = process.stdout + "\n" + process.stderr
        code = process.returncode

    except (OSError, subprocess.TimeoutExpired) as error:
        output = type(error).__name__
        code = -1

    (REPORTS / f"{name}.txt").write_text(
        output,
        encoding="utf-8",
    )

    results[name] = {
        "exit_code": code,
        "passed": code == 0,
    }

    print("\n".join(output.splitlines()[-12:]))
    print("PASS" if code == 0 else "REVIEW")


def license_inventory():
    items = []

    for package in distributions():
        metadata = package.metadata

        items.append(
            {
                "name": metadata.get("Name", "Unknown"),
                "version": package.version,
                "license_expression": metadata.get("License-Expression", ""),
                "license": metadata.get("License", ""),
                "classifiers": [
                    value
                    for value in metadata.get_all("Classifier", [])
                    if value.startswith("License ::")
                ],
                "license_files": [
                    str(path)
                    for path in package.files or []
                    if "license" in str(path).lower() or "copying" in str(path).lower()
                ],
            }
        )

    items.sort(key=lambda item: item["name"].casefold())

    (REPORTS / "license-inventory.json").write_text(
        json.dumps(items, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\n=== LICENSE INVENTORY ===")

    for item in items:
        license_name = (
            item["license_expression"]
            or item["license"]
            or "; ".join(item["classifiers"])
            or "MANUAL REVIEW REQUIRED"
        )

        print(
            item["name"],
            item["version"],
            license_name[:100],
        )


def database_check():
    from updatepilot.ai_assistant import initialize_assessments
    from updatepilot.database import connection, initialize
    from updatepilot.settings import initialize_settings
    from updatepilot.update_execution import initialize_execution

    # Exercise the actual schema without reading or creating a user's workspace.
    with TemporaryDirectory(prefix="updatepilot-release-gate-") as directory:
        db = Path(directory) / "synthetic.db"
        initialize(db)
        initialize_execution(db)
        initialize_assessments(db)
        initialize_settings(db)

        with connection(db) as con:
            integrity = con.execute("PRAGMA integrity_check").fetchall()
            violations = con.execute("PRAGMA foreign_key_check").fetchall()

    passed = len(integrity) == 1 and integrity[0][0] == "ok" and not violations

    results["database_integrity"] = {
        "passed": passed,
        "foreign_key_violations": len(violations),
    }

    print("\nDatabase integrity:", "PASS" if passed else "FAIL")


def main():
    if not QUALITY.is_file():
        raise SystemExit("Quality environment missing.")

    check(
        "lint",
        QUALITY,
        [
            "-m",
            "ruff",
            "check",
            "updatepilot",
            "tests",
            "--select",
            "E,F,I,B,UP,SIM",
        ],
    )

    check(
        "format",
        QUALITY,
        [
            "-m",
            "ruff",
            "format",
            "--check",
            "updatepilot",
            "tests",
        ],
    )

    check(
        "typing",
        QUALITY,
        [
            "-m",
            "mypy",
            "updatepilot",
            "--python-executable",
            str(RUNTIME),
            "--check-untyped-defs",
        ],
    )

    check(
        "security",
        QUALITY,
        [
            "-m",
            "bandit",
            "-r",
            "updatepilot",
            "-ll",
        ],
    )

    check(
        "dependencies",
        RUNTIME,
        [
            "-m",
            "pip",
            "check",
        ],
    )

    check(
        "dependency_audit",
        QUALITY,
        [
            "-m",
            "pip_audit",
            "-r",
            "requirements.lock.txt",
            "--no-deps",
            "--disable-pip",
        ],
    )

    check(
        "regression_tests",
        RUNTIME,
        [
            "-m",
            "unittest",
            "discover",
            "-s",
            "tests",
            "-v",
        ],
    )

    check(
        "compilation",
        RUNTIME,
        [
            "-m",
            "compileall",
            "-q",
            "updatepilot",
            "tests",
        ],
    )

    database_check()
    license_inventory()

    passed = all(item["passed"] for item in results.values())

    report = {
        "created_at": datetime.now(UTC).isoformat(),
        "automated_gate_passed": passed,
        "checks": results,
        "manual_release_checks": {
            "browser_acceptance": "pending",
            "commercial_license_review": "pending",
            "clean_machine_installation": "pending",
            "real_update_execution": "not_released",
        },
        "production_release_approved": False,
    }

    (REPORTS / "release-gate.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\n=== RELEASE QUALITY SUMMARY ===")

    for name, result in results.items():
        print(
            name,
            "PASS" if result["passed"] else "REVIEW",
        )

    print(
        "\nAUTOMATED QUALITY GATE:",
        "PASS" if passed else "REVIEW REQUIRED",
    )

    print("Manual release approval remains pending.")

    return 0 if passed else 1


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())
