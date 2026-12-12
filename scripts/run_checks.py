"""Run the required checks in order and save their real console output."""

import os
import platform
import shlex
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
CHECKS = [
    (
        "1. black",
        [
            PYTHON,
            "-m",
            "black",
            "--check",
            "--diff",
            "src",
            "tests",
            "scripts",
            "vulture_whitelist.py",
        ],
    ),
    ("2. flake8", [PYTHON, "-m", "flake8", "src", "--extend-ignore=CCR001"]),
    (
        "3. Cognitive complexity",
        [
            PYTHON,
            "-m",
            "flake8",
            "src",
            "--select=CCR001",
            "--max-cognitive-complexity=7",
        ],
    ),
    ("4. pyrefly", ["pyrefly", "check", "--config", "pyrefly.toml"]),
    ("5. vulture", [PYTHON, "-m", "vulture", "src", "vulture_whitelist.py"]),
    ("6. bandit", [PYTHON, "-m", "bandit", "-r", "src"]),
    ("7. pytest", [PYTHON, "-m", "pytest", "-q"]),
]


def main() -> int:
    report = ROOT / "reports" / "ci-report.md"
    report.parent.mkdir(exist_ok=True)
    with report.open("w", encoding="utf-8") as output:
        output.write("# Фактический отчёт\n\n")
        output.write(f"Python: {platform.python_version()}\n\n")
        commit = os.getenv("GITHUB_SHA", "local")
        output.write(f"Commit: `{commit}`\n\n")
        for package in (
            "black",
            "flake8",
            "flake8-cognitive-complexity",
            "pyrefly",
            "vulture",
            "bandit",
            "pytest",
        ):
            output.write(f"- {package}: {version(package)}\n")
        output.write("\n")
        for title, command in CHECKS:
            print(title, flush=True)
            result = subprocess.run(
                command,
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            print(result.stdout, end="", flush=True)
            output.write(f"## {title}\n\n")
            output.write(f"Команда: `{shlex.join(command)}`\n\n")
            output.write(f"Код возврата: **{result.returncode}**\n\n")
            output.write(f"```text\n{result.stdout}\n```\n\n")
            output.flush()
            if result.returncode != 0:
                output.write("Цепочка остановлена на неуспешной проверке.\n")
                return result.returncode
        output.write("Все шесть анализаторов и pytest завершились с кодом 0.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
