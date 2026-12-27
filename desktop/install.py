"""Build and install the alpha for this Mac. Nothing is published. Requires macOS 14+."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from reflexlab.desktop import EXTENSION, HOME, HOST  # noqa: E402

APP_ID = "lab.reflexlab.desktop"
APP_NAME = "ReflexLab.app"
COMPONENTS = [
    "__init__",
    "models",
    "metrics",
    "shopping",
    "desktop",
    "desktop_bridge",
    "live_models",
    "catalog",
    "catalog_locator",
    "catalog_readiness",
    "pointer",
    "drag",
    "mac_drag",
    "mac_pointer",
    "catalog_pointer",
    "catalog_commands",
    "desktop_catalog",
]


def run(*args):
    subprocess.run(list(map(str, args)), check=True)


def build(app, python, browser, catalog_python=None, *, trial_assets=None):
    resources = app / "Contents/Resources"
    mac = app / "Contents/MacOS"
    mac.mkdir(parents=True)
    (resources / "reflexlab").mkdir(parents=True)
    components = list(COMPONENTS)
    if trial_assets:
        components += [
            "trial_setup",
            "trial_demo",
            "trial_models",
            "core",
            "runner",
            "providers",
            "tasks",
        ]
    for name in components:
        shutil.copyfile(
            ROOT / "reflexlab" / (name + ".py"),
            resources / "reflexlab" / (name + ".py"),
        )
    shutil.copyfile(
        ROOT / "reflexlab/catalog_dom.js", resources / "reflexlab/catalog_dom.js"
    )
    if catalog_python or trial_assets:
        helper = mac / "ReflexLabVision"
        run(
            "xcrun",
            "swiftc",
            "-target",
            platform.machine() + "-apple-macos14.0",
            "-parse-as-library",
            "-O",
            ROOT / "reflexlab/catalog_vision.swift",
            "-o",
            helper,
        )
        run("codesign", "--force", "--sign", "-", helper)
    source = ROOT / "desktop"
    shutil.copyfile(source / "dispatch.py", resources / "dispatch.py")
    # Give new workers distinct URLs even when a local rebuild keeps the same version.
    ext = resources / "extension"
    ext.mkdir()
    manifest = json.loads((source / "extension/manifest.json").read_text())
    code = (source / "extension/worker.js").read_bytes()
    name = "worker-" + hashlib.sha256(code).hexdigest()[:12] + ".js"
    manifest["background"]["service_worker"] = name
    (ext / name).write_bytes(code)
    (ext / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (resources / "settings.json").write_text(
        json.dumps(
            {
                "browser": str(browser) if browser else None,
                "catalog": bool(catalog_python),
            }
        )
    )
    modes = ["ui", "host", "mcp"]
    if catalog_python or trial_assets:
        modes.append("catalog")
    if trial_assets:
        modes.extend(["setup", "regular-host"])
        from desktop.trial_runtime import bundle_data

        bundle_data(trial_assets, resources)
    for mode in modes:
        handler = resources / ("reflexlab-" + mode)
        if trial_assets:
            handler.write_text(
                "#!/bin/sh\nset -eu\n"
                'here="$(CDPATH= cd -- "$(/usr/bin/dirname "$0")" && pwd -P)"\n'
                'exec /usr/bin/env -i HOME="$HOME" PATH="/usr/bin:/bin:/usr/sbin:/sbin" '
                'TMPDIR="${TMPDIR:-/tmp}" LANG="en_US.UTF-8" USER="${USER:-}" '
                '"$here/runtime/bin/python3.11" -I -S -B "$here/dispatch.py" '
                + mode
                + ' "$@"\n'
            )
        else:
            handler.write_text(
                "#!/bin/sh\nset -eu\n"
                'here="$(cd "$(dirname "$0")" && pwd)"\n'
                "exec "
                + shlex.quote(str(catalog_python if mode == "catalog" else python))
                + (" -I -B" if mode == "catalog" else " -I -S -B")
                + ' "$here/dispatch.py" '
                + mode
                + ' "$@"\n'
            )
        handler.chmod(0o755)
    info = dict(
        CFBundleDisplayName="ReflexLab",
        CFBundleIdentifier=APP_ID,
        CFBundleExecutable="ReflexLab",
        CFBundleIconFile="ReflexLab.icns",
        CFBundlePackageType="APPL",
        CFBundleName="ReflexLab",
        CFBundleShortVersionString="0.3.0",
        CFBundleVersion="2",
        NSHighResolutionCapable=True,
        LSMinimumSystemVersion="14.0",
        LSUIElement=True,
        LSMultipleInstancesProhibited=True,
    )
    if trial_assets:
        info.update(
            CFBundleDisplayName="ReflexLab Trial",
            CFBundleName="ReflexLab Trial",
            CFBundleIdentifier=APP_ID + ".trial",
            ReflexLabTrial=True,
        )
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps(info))
    icons = app.parent / "ReflexLab.iconset"
    icons.mkdir()
    run("xcrun", "swift", source / "icon.swift", icons)
    run("iconutil", "-c", "icns", icons, "-o", resources / "ReflexLab.icns")
    run(
        "xcrun",
        "swiftc",
        "-swift-version",
        "5",
        "-target",
        platform.machine() + "-apple-macos14.0",
        "-parse-as-library",
        *sorted((source / "mac").glob("*.swift")),
        "-o",
        mac / "ReflexLab",
    )
    run("codesign", "--force", "--sign", "-", app)
    run("codesign", "--verify", "--strict", app)


def install(args):
    if sys.platform != "darwin" or int(platform.mac_ver()[0].split(".")[0]) < 14:
        raise SystemExit("ReflexLab Desktop requires macOS 14+.")
    python = Path(sys.executable).resolve()
    if sys.version_info < (3, 11):
        raise SystemExit("Run this with Python 3.11+.")
    if args.chrome:
        browser = None
        profile = Path.home() / "Library/Application Support/Google/Chrome"
    else:
        browser = (
            Path(args.browser).expanduser().resolve()
            if args.browser
            else HOME / "Runtimes/Google Chrome for Testing.app"
        )
        if browser.suffix == ".app":
            browser = browser / "Contents/MacOS" / browser.stem
        if not browser.is_file() or browser.name not in (
            "Google Chrome for Testing",
            "Chromium",
        ):
            raise SystemExit(
                "Pass --browser '/path/to/Google Chrome for Testing.app' or --chrome. See docs/desktop.md."
            )
        profile = HOME / "Browser"
    catalog_python = None
    if args.catalog_python:
        if not browser:
            raise SystemExit(
                "Catalog tasks require a separate Chrome for Testing browser."
            )
        # Keep the venv symlink. Resolving it would discard the installed Playwright package.
        catalog_python = Path(args.catalog_python).expanduser().absolute()
        run(
            catalog_python,
            "-I",
            "-B",
            "-c",
            "import sys; assert sys.version_info >= (3,11); import playwright.async_api",
        )
    parent = Path.home() / "Applications"
    parent.mkdir(exist_ok=True)
    dest = parent / APP_NAME
    if dest.is_symlink() or (
        dest.exists()
        and (
            not args.replace
            or plistlib.loads((dest / "Contents/Info.plist").read_bytes()).get(
                "CFBundleIdentifier"
            )
            != APP_ID
        )
    ):
        raise SystemExit(
            "App already exists. Quit ReflexLab and its test browser, then use --replace for an upgrade."
        )
    manifest = profile / "NativeMessagingHosts" / (HOST + ".json")
    resources = dest / "Contents/Resources"
    descriptor = {
        "name": HOST,
        "type": "stdio",
        "path": str(resources / "reflexlab-host"),
        "description": "ReflexLab read-only shopping adapter",
        "allowed_origins": ["chrome-extension://" + EXTENSION + "/"],
    }
    if manifest.is_symlink() or (
        manifest.exists() and json.loads(manifest.read_text()) != descriptor
    ):
        raise SystemExit("A different native host is installed. No changes made.")
    with tempfile.TemporaryDirectory(prefix=".reflexlab-", dir=parent) as staging:
        stage = Path(staging) / APP_NAME
        build(stage, python, browser, catalog_python)
        profile.mkdir(exist_ok=True, parents=True, mode=0o700)
        manifest.parent.mkdir(exist_ok=True, mode=0o700)
        prior = stage.parent / "Previous.app"
        if dest.exists():
            dest.rename(prior)
        try:
            stage.rename(dest)
            if not manifest.exists():
                with manifest.open("x") as f:
                    json.dump(descriptor, f, indent=2)
        except BaseException:
            if dest.exists() and not stage.exists():
                dest.rename(stage)
            if prior.exists():
                prior.rename(dest)
            raise
    print("Installed", dest)
    if args.chrome:
        print("Load unpacked in Chrome:", resources / "extension")
    print("MCP command:", resources / "reflexlab-mcp")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--browser", help="Path to Chrome for Testing or Chromium")
    modes.add_argument(
        "--chrome",
        action="store_true",
        help="Register host for manual extension loading in Google Chrome",
    )
    parser.add_argument(
        "--catalog-python",
        help="Enable named catalog tasks with a Python 3.11+ environment containing Playwright",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Upgrade this user's existing ReflexLab app",
    )
    os.umask(0o077)
    install(parser.parse_args())
