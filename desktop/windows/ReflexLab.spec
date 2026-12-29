# One embedded runtime, two entry points. GUI builds do not provide stdio.
from pathlib import Path

app = Path(SPECPATH)
root = app.parents[1]
analysis = Analysis(
    [str(app / "entry.py")],
    pathex=[str(root)],
    datas=[
        (str(root / "reflexlab/catalog_dom.js"), "reflexlab"),
        (str(app / "labels.tsv"), "desktop/windows"),
        (str(app / "ReflexLab.ico"), "desktop/windows"),
    ],
    excludes=["AppKit", "ApplicationServices", "Quartz", "objc", "playwright"],
)
bundle = PYZ(analysis.pure)


def program(name, console):
    return EXE(
        bundle,
        analysis.scripts,
        [],
        exclude_binaries=True,
        name=name,
        console=console,
        icon=str(app / "ReflexLab.ico"),
        upx=False,
    )


gui = program("ReflexLab", False)
bridge = program("ReflexLabBridge", True)
COLLECT(gui, bridge, analysis.binaries, analysis.datas, name="ReflexLab", upx=False)
