"""Install local dependencies and launch the isolated Seatly demo."""

import argparse
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "frontend"
VENV = ROOT / ".venv"


def run(*command, cwd=ROOT):
    subprocess.run(command, cwd=cwd, check=True)


def prepare(rebuild):
    python = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        print("Creating a private Python environment...", flush=True)
        venv.create(VENV, with_pip=True)
    requirements = ROOT / "backend" / "requirements.txt"
    marker = VENV / "seatly-installed.txt"
    if rebuild or not marker.exists() or marker.read_bytes() != requirements.read_bytes():
        run(python, "-m", "pip", "install", "-r", requirements)
        marker.write_bytes(requirements.read_bytes())
    if rebuild or not (WEB / "dist" / "index.html").is_file():
        npm = shutil.which("npm")
        if not npm:
            raise SystemExit("Install Node.js 22 with npm and run this command again.")
        run(npm, "ci", cwd=WEB)
        run(npm, "run", "build", cwd=WEB)
    return python


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rebuild", action="store_true", help="Reinstall dependencies and rebuild the SPA"
    )
    parser.add_argument(
        "--check", action="store_true", help="Prepare and verify the installation, then exit"
    )
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if sys.version_info < (3, 11):  # noqa: UP036 - help users launching with older Python
        raise SystemExit("Use Python 3.11 or newer.")
    try:
        python = prepare(args.rebuild)
        if args.check:
            run(python, "-c", "import backend.server; print('Seatly API and web build ready.')")
            return
        print(
            f"Open http://127.0.0.1:{args.port} when the server starts. Press Ctrl+C to stop.",
            flush=True,
        )
        run(python, "-m", "backend.server", "--demo", "--port", str(args.port))
    except KeyboardInterrupt:
        pass
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from None


if __name__ == "__main__":
    main()
