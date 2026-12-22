"""Press only GitHub Desktop's publish/push control on a verified branch."""

import time

from .agent import require
from .models import now


def publish(repository, branch, evidence):
    import AppKit as appkit
    import ApplicationServices as ax

    def attr(node, key):
        return ax.AXUIElementCopyAttributeValue(node, "AX" + key, None)[1]

    def buttons(node, depth=0):
        if depth > 14:
            return
        if attr(node, "Role") == "AXButton":
            yield str(attr(node, "Title") or ""), node
            return
        for child in attr(node, "Children") or []:
            yield from buttons(child, depth + 1)

    apps = appkit.NSRunningApplication.runningApplicationsWithBundleIdentifier_(
        "com.github.GitHubClient"
    )
    require(len(apps) == 1, "Open GitHub Desktop")
    app = apps[0]
    app.activateWithOptions_(appkit.NSApplicationActivateIgnoringOtherApps)
    root = ax.AXUIElementCreateApplication(app.processIdentifier())
    deadline = now() + 45000
    evidence.update(app="GitHub Desktop", method="AXPress")
    while now() < deadline:
        window = attr(root, "FocusedWindow")
        if window and app.isActive():
            controls = list(buttons(window))
            labels = [t for t, _ in controls]
            if (
                "Current Repository " + repository in labels
                and "Current Branch " + branch in labels
            ):
                for title, button in controls:
                    if title.split(" Last ")[0] in (
                        "Publish branch",
                        "Push origin",
                    ) or title.startswith(("Publish branch ", "Push origin ")):
                        if not attr(button, "Enabled"):
                            continue
                        require(
                            app.isActive() and attr(root, "FocusedWindow") == window,
                            "Focus changed",
                        )
                        require(
                            ax.AXUIElementPerformAction(button, "AXPress") == 0,
                            "Desktop rejected press",
                        )
                        evidence.update(
                            button="Publish branch"
                            if title.startswith("Publish")
                            else "Push origin",
                            ready_ms=now() - (deadline - 45000),
                        )
                        return
        time.sleep(0.2)
    raise TimeoutError("Verified publish control not found")
