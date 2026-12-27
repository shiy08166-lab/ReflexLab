"""Create an ad hoc macOS trial image from pinned artifacts. No network or publishing."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile

from desktop.install import build
from desktop.trial_runtime import ROOT, digest
from reflexlab.desktop_bridge import VERSION
from scripts.build_sculta_explorer import PAGE, refresh

APP = "ReflexLab Trial.app"
STEM = f"ReflexLab-{VERSION}"


def check_bundle(app):
    """Reject build-machine paths, loose links and unexpected private state."""
    resources = app / "Contents/Resources"
    if json.loads((resources / "settings.json").read_text()) != {"trial": True}:
        raise ValueError("Non-portable settings")
    disallowed = {
        ".env",
        ".env.local",
        ".git",
        ".DS_Store",
        "__pycache__",
        "current.json",
        "browser.json",
        "runs",
        "NativeMessagingHosts",
    }
    forbidden = [
        str(Path.home()).encode(),
        str(ROOT).encode(),
        b"github_pat_",
        b"sk-or-v1-",
        b".cc-switch/",
        b".codex/auth",
    ]
    for path in app.rglob("*"):
        if (
            path.is_symlink()
            or path.name in disallowed
            or path.suffix in {".pyc", ".p12", ".key", ".db"}
        ):
            raise ValueError(f"Unexpected bundle entry: {path.name}")
        if path.is_file():
            data = path.read_bytes()
            if any(value in data for value in forbidden):
                raise ValueError(f"Check portable contents of {path.name}")
            # The pinned Node binary includes upstream build-root literals.
            # Only its vendor /build/ws/ prefix is excluded from this second check.
            if path == resources / "packages/playwright/driver/node":
                data = re.sub(rb"/Users/[^/\x00]+/build/ws/", b"", data)
            if b"/Users/" in data or re.search(
                rb"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----\s+[A-Za-z0-9+/=]{32,}", data
            ):
                raise ValueError(f"Check portable contents of {path.name}")
    subprocess.run(
        ["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)], check=True
    )


def package(assets, output):
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise SystemExit("Build this trial on an Apple Silicon Mac.")
    html = PAGE.read_text(encoding="utf-8")
    if refresh(html) != html:
        raise SystemExit("Refresh the explorer before packaging.")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise SystemExit("Use a new output folder.")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        root = Path(tmp)
        disk = root / "volume"
        disk.mkdir()
        staged = root / "artifacts"
        staged.mkdir()
        image = staged / f"{STEM}-macOS-arm64.dmg"
        report = staged / f"{STEM}-Explorer.html"
        source = root / APP
        build(source, None, None, trial_assets=assets)
        check_bundle(source)
        source.rename(disk / APP)
        (disk / "Applications").symlink_to("/Applications", target_is_directory=True)
        shutil.copyfile(ROOT / "desktop/welcome.html", disk / "Start Here.html")
        shutil.copyfile(PAGE, disk / "Explorer.html")
        shutil.copyfile(PAGE, report)
        subprocess.run(
            [
                "/usr/bin/hdiutil",
                "create",
                "-volname",
                "ReflexLab Trial",
                "-srcfolder",
                str(disk),
                "-fs",
                "HFS+",
                "-format",
                "UDZO",
                str(image),
            ],
            check=True,
        )
        subprocess.run(["/usr/bin/hdiutil", "verify", str(image)], check=True)
        (staged / "SHA256SUMS.txt").write_text(
            "".join(f"{digest(f)}  {f.name}\n" for f in [image, report]),
            encoding="utf-8",
        )
        staged.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    opts = parser.parse_args()
    package(opts.assets.resolve(), opts.out.resolve())
