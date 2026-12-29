"""Qualify wheel/source installation and synthetic application contracts."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--tables", action="store_true", help="qualify the installed tables extra")
    args = parser.parse_args()
    if args.tables and sys.version_info < (3, 14):
        parser.error("--tables requires Python 3.14 or newer")

    directory = args.directory.resolve()
    artifacts = sorted([*directory.glob("*.whl"), *directory.glob("*.tar.gz")])
    assert len(artifacts) == 2
    for artifact in artifacts:
        with tempfile.TemporaryDirectory() as temporary:
            outside = Path(temporary)
            environment = outside / "env"
            subprocess.run(["uv", "venv", str(environment), "--python", sys.executable], check=True)
            python = environment / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
            requirement = f"{artifact}[tables]" if args.tables else str(artifact)
            subprocess.run(["uv", "pip", "install", "--python", str(python), requirement], check=True, cwd=outside)
            tests = [str(python), "-I", "-m", "unittest", "discover", "-s", str(ROOT / "tests"), "-v"]
            if args.tables:
                subprocess.run([str(python), "-I", "-c", (
                    "from headless_spreadsheets import Cell, SourceColumn, SourceRow, TableSnapshot; "
                    "from headless_spreadsheets.serialization import scalar_text"
                )], check=True, cwd=outside)
                tests.extend(("-p", "test_table.py"))
            else:
                subprocess.run([str(python), "-I", "-c", (
                    "from importlib.util import find_spec; from carets.components import TableModel; "
                    "assert find_spec('headless_spreadsheets') is None"
                )], check=True, cwd=outside)
            subprocess.run(tests, check=True, cwd=outside)
            subprocess.run(["uv", "pip", "check", "--python", str(python)], check=True, cwd=outside)


if __name__ == "__main__":
    main()
