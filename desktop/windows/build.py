"""Build an unsigned Windows x64 preview in a fresh, isolated staging directory."""

import hashlib
from importlib.metadata import distribution
import json
import os
import re
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


from desktop.windows.codex import CHECKLIST


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT = ROOT / "dist"
NAME = "ReflexLab-Windows-x64-preview"


def checklist():
    """Identify the PR source, not GitHub's temporary merge commit."""
    source = (HERE / CHECKLIST).read_text(encoding="utf-8")
    marker = 'name="reflexlab-revision" content="source"'
    if source.count(marker) != 1:
        raise ValueError("Missing checklist revision marker.")
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return source
    if os.environ.get("GITHUB_EVENT_NAME") == "pull_request":
        event = json.loads(
            Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8")
        )
        revision = event["pull_request"]["head"]["sha"]
    else:
        revision = os.environ["GITHUB_SHA"]
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError("Invalid checklist source revision.")
    return source.replace(marker, marker.replace('"source"', f'"{revision[:12]}"'))


def notices(app):
    out = app / "licenses"
    out.mkdir()
    python = Path(sys.base_prefix)
    shutil.copyfile(python / "LICENSE.txt", out / "Python.txt")
    for item in (python / "tcl").glob("*/license.terms"):
        shutil.copyfile(item, out / (item.parent.name + ".txt"))
    for package in (
        "anyio",
        "certifi",
        "h11",
        "httpcore",
        "httpx",
        "idna",
        "typing-extensions",
        "pyinstaller",
    ):
        dist = distribution(package)
        for file in dist.files or []:
            if file.name.upper().startswith(
                ("LICENSE", "COPYING")
            ) and ".dist-info/" in str(file):
                shutil.copyfile(
                    file.locate(), out / f"{package}-{dist.version}-{file.name}"
                )


def build():
    if (
        sys.platform != "win32"
        or platform.machine().lower() not in {"amd64", "x86_64"}
        or sys.maxsize <= 2**32
    ):
        raise SystemExit("Build with Windows x64 Python.")
    OUTPUT.mkdir(exist_ok=True)
    with TemporaryDirectory() as temp:
        stage = Path(temp)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "PyInstaller",
                "--distpath",
                str(stage),
                "--workpath",
                str(stage / "build"),
                str(HERE / "ReflexLab.spec"),
            ],
            cwd=ROOT,
            check=True,
        )
        app = stage / "ReflexLab"
        (app / "extension").mkdir()
        # Only known source files enter the archive alongside the frozen application.
        for name in ("manifest.json", "worker.js"):
            shutil.copyfile(ROOT / "desktop/extension" / name, app / "extension" / name)
        shutil.copyfile(ROOT / "LICENSE", app / "LICENSE")
        shutil.copyfile(ROOT / "docs/windows.md", app / "README.txt")
        (app / CHECKLIST).write_text(checklist(), encoding="utf-8", newline="\n")
        notices(app)
        archive = stage / (NAME + ".zip")
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as z:
            for path in sorted(app.rglob("*")):
                if path.is_file():
                    z.write(path, path.relative_to(stage))
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        shutil.copyfile(archive, OUTPUT / archive.name)
        (OUTPUT / (NAME + ".sha256")).write_text(
            f"{digest}  {archive.name}\n", encoding="ascii", newline="\n"
        )
        print(archive.name, digest)


if __name__ == "__main__":
    build()
