"""Entrypoint copied into the app. Python runs isolated from the caller's project."""

from pathlib import Path
import sys

resources = Path(__file__).resolve().parent
sys.path.insert(0, str(resources))
if (resources / "packages").is_dir():
    sys.path.insert(1, str(resources / "packages"))
from reflexlab.desktop_bridge import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(resources, sys.argv[1], sys.argv[2:]))
