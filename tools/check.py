"""Runs the tests in a container with a real Home Assistant.

    docker build -t lt-ha-tests tools
    python tools/check.py [pytest arguments]

On Windows it uses the docker of WSL.
"""

import io
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = 'mkdir /w && cd /w && tar x && PYTHONPATH=/w timeout 100 python tools/run_tests.py -q -p no:cacheprovider --timeout 20 --show-capture=no --tb=short "$@"'


def main() -> int:
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w") as tar:
        for each in ROOT.rglob("*"):
            name = each.relative_to(ROOT)
            if each.is_file() and not {".git", "__pycache__"} & set(name.parts):
                tar.add(each, name.as_posix())
    docker = ["wsl", "-e", "docker"] if sys.platform == "win32" else ["docker"]
    done = subprocess.run(
        [*docker, "run", "-i", "--rm", "--memory", "2g", "lt-ha-tests", "sh", "-c", SCRIPT, "sh", *sys.argv[1:]],
        input=packed.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
    )
    sys.stdout.reconfigure(encoding="utf-8")
    print(done.stdout.decode("utf-8", "replace"))
    return done.returncode


if __name__ == "__main__":
    sys.exit(main())
