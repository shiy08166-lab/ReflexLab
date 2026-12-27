"""Build-time helpers for the Apple Silicon trial. Never copy a developer environment."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PYTHON_URL = "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.11.18%2B20261215-aarch64-apple-darwin-pgo%2Blto-full.tar.zst"
PYTHON_SHA256 = "e10b35c8e3185872ca9b7419f7bf8950e3f2f51eb70ad48d21fc9624d7de83ac"
LOCK = ROOT / "desktop/trial-requirements.txt"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_file(path, expected):
    if path.is_symlink() or not path.is_file() or digest(path) != expected:
        raise ValueError(f"Unexpected build input: {path.name}")


def checked_wheels(folder):
    pins = {}
    for line in LOCK.read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        spec, sha = line.split(" --hash=sha256:")
        if not re.fullmatch(r"[a-f0-9]{64}", sha) or sha in pins:
            raise ValueError("Invalid wheel lock")
        pins[sha] = spec
    wheels = {}
    for p in sorted(folder.glob("*.whl")):
        sha = digest(p)
        if p.is_symlink() or sha not in pins or sha in wheels:
            raise ValueError(f"Unpinned wheel: {p.name}")
        wheels[sha] = p
    if not pins or set(wheels) != set(pins):
        raise ValueError("Missing locked wheels")
    return [(pins[sha], wheels[sha]) for sha in pins]


def copy_stream(stream, dest, executable=False):
    dest.parent.mkdir(exist_ok=True, parents=True)
    with dest.open("xb") as out:
        shutil.copyfileobj(stream, out)
    dest.chmod(0o755 if executable else 0o644)


def path_parts(name):
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name or not p.parts:
        raise ValueError("Invalid distribution path")
    return p.parts


def runtime_path(name):
    parts = path_parts(name)
    if parts[:2] == ("python", "licenses"):
        return Path("Notices/Python", *parts[2:])
    if parts[:2] != ("python", "install"):
        return None
    rel = parts[2:]
    if rel in (("bin", "python3.11"), ("lib", "libpython3.11.dylib")):
        return Path("runtime", *rel)
    if rel[:2] != ("lib", "python3.11"):
        return None
    omitted = {
        "__pycache__",
        "site-packages",
        "ensurepip",
        "idlelib",
        "turtledemo",
        "test",
        "tests",
        "tkinter",
        "venv",
        "lib2to3",
    }
    if omitted.intersection(rel) or any(k.startswith("config-") for k in rel):
        return None
    if rel[-1].startswith("_tkinter.") or not rel[-1].endswith((".py", ".so", ".txt")):
        return None
    return Path("runtime", *rel)


def install_python(archive, resources):
    import zstandard

    check_file(archive, PYTHON_SHA256)
    zstd = zstandard.ZstdDecompressor()
    with archive.open("rb") as raw, zstd.stream_reader(raw) as stream:
        with tarfile.open(fileobj=stream, mode="r|") as tar:
            for member in tar:
                if not member.isfile():
                    continue
                rel = runtime_path(member.name)
                if rel is None:
                    continue
                with tar.extractfile(member) as source:
                    copy_stream(source, resources / rel, member.mode & 0o111)
    for rel in (
        "runtime/bin/python3.11",
        "runtime/lib/python3.11/os.py",
        "Notices/Python/LICENSE.cpython.txt",
    ):
        if not (resources / rel).is_file():
            raise ValueError("Python archive is missing a required component")


def install_packages(wheels, resources):
    target = resources / "packages"
    for _, filename in wheels:
        with zipfile.ZipFile(filename) as z:
            for item in z.infolist():
                if item.is_dir():
                    continue
                parts = path_parts(item.filename)
                if parts[0].endswith(".data") or "__pycache__" in parts:
                    continue
                if parts[0] == "greenlet" and len(parts) > 1 and parts[1] == "tests":
                    continue
                if parts[-1].endswith((".pyc", ".pth")):
                    continue
                dest = target.joinpath(*parts)
                with z.open(item) as source:
                    copy_stream(source, dest, item.filename == "playwright/driver/node")
    if not (target / "playwright/driver/node").is_file():
        raise ValueError("Missing browser driver")
    notices = resources / "Notices"
    shutil.copyfile(ROOT / "LICENSE", notices / "ReflexLab.txt")
    labels = [
        "ReflexLab Desktop trial",
        "",
        "The Python runtime comes from Astral python-build-standalone.",
        PYTHON_URL,
        "Python license texts are in Notices/Python.",
        "Third-party packages retain their license files under packages.",
        "The PyObjC projects share the MIT notice in the Cocoa wheel.",
        "Playwright includes the Node.js notice in playwright/driver/LICENSE.",
        "No browser is included.",
        "",
    ]
    (notices / "Components.txt").write_text(
        "\n".join(labels + [name for name, _ in wheels]) + "\n"
    )


def sign_runtime(resources):
    for subtree in ("runtime", "packages"):
        for file in sorted((resources / subtree).rglob("*")):
            if not file.is_file():
                continue
            if file.name not in {"node", "python3.11"} and file.suffix not in {
                ".so",
                ".dylib",
            }:
                continue
            # Drop wheel vendors' local debug paths before local code signing.
            if file.suffix == ".so" and subtree == "packages":
                subprocess.run(
                    ["/usr/bin/xcrun", "strip", "-S", str(file)],
                    check=True,
                    capture_output=True,
                )
            subprocess.run(
                ["/usr/bin/codesign", "--force", "--sign", "-", str(file)],
                check=True,
                capture_output=True,
            )


def bundle_data(assets, resources):
    wheels = checked_wheels(assets / "wheels")
    install_python(assets / "python-full.tar.zst", resources)
    install_packages(wheels, resources)
    sign_runtime(resources)
    shutil.copyfile(ROOT / "docs/sculta-explorer.html", resources / "Explorer.html")
    (resources / "settings.json").write_text(json.dumps({"trial": True}) + "\n")
