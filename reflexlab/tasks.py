"""Authored held-out benchmark tasks and fixture labels. No personal data."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Stage:
    reference_intent: str  # only offline smoke planner uses this
    labels: tuple[str, ...]
    correct_label: str


@dataclass(frozen=True)
class Task:
    name: str
    goal: str
    stages: tuple[Stage, ...]


TASKS = (
    Task(
        "workspace",
        "First switch the workspace to a dark appearance, then reduce spacing to fit more rows, then activate a weekly summary.",
        (
            Stage(
                "choose dark appearance",
                (
                    "Light appearance",
                    "Night appearance",
                    "Follow system",
                    "High contrast",
                    "Warm palette",
                    "Reset theme",
                ),
                "Night appearance",
            ),
            Stage(
                "reduce spacing to fit more rows",
                (
                    "Comfort spacing",
                    "Wide spacing",
                    "Compact spacing",
                    "Large text",
                    "Reset spacing",
                    "Fit page",
                ),
                "Compact spacing",
            ),
            Stage(
                "activate a weekly summary",
                (
                    "Daily digest",
                    "Weekly digest",
                    "Monthly digest",
                    "Mute updates",
                    "Immediate alert",
                    "Disable digest",
                ),
                "Weekly digest",
            ),
        ),
    ),
    Task(
        "document",
        "First arrange the draft from newest to oldest, then save an editable copy, then show only pending items.",
        (
            Stage(
                "sort newest first",
                (
                    "Name ascending",
                    "Oldest first",
                    "Newest first",
                    "Largest first",
                    "Random order",
                    "Priority order",
                ),
                "Newest first",
            ),
            Stage(
                "save an editable copy",
                (
                    "Export PDF",
                    "Duplicate editable",
                    "Print",
                    "Archive original",
                    "Share link",
                    "Discard draft",
                ),
                "Duplicate editable",
            ),
            Stage(
                "show only pending items",
                (
                    "Show completed",
                    "Awaiting review",
                    "Show all",
                    "Hide draft",
                    "Recent edits",
                    "Show archived",
                ),
                "Awaiting review",
            ),
        ),
    ),
    Task(
        "inbox",
        "First silence immediate alerts, then display starred messages, then archive the selected conversation.",
        (
            Stage(
                "silence immediate alerts",
                (
                    "Notify immediately",
                    "Pause alerts",
                    "Enable sounds",
                    "Weekly digest",
                    "Test sound",
                    "Reset alerts",
                ),
                "Pause alerts",
            ),
            Stage(
                "display starred messages",
                (
                    "All mail",
                    "Unread only",
                    "Favorites",
                    "Sent messages",
                    "Spam folder",
                    "Sort by sender",
                ),
                "Favorites",
            ),
            Stage(
                "archive selected conversation",
                (
                    "Archive conversation",
                    "Mark unread",
                    "Delete conversation",
                    "Forward",
                    "Reply",
                    "Pin conversation",
                ),
                "Archive conversation",
            ),
        ),
    ),
    Task(
        "schedule",
        "First show the seven-day calendar, then create a tentative draft event, then switch to UTC time.",
        (
            Stage(
                "show seven-day calendar",
                (
                    "Daily view",
                    "Weekly view",
                    "Monthly view",
                    "Year view",
                    "Agenda list",
                    "Hide weekends",
                ),
                "Weekly view",
            ),
            Stage(
                "create tentative draft event",
                (
                    "Publish event",
                    "New draft event",
                    "Delete event",
                    "Accept event",
                    "Invite team",
                    "Export calendar",
                ),
                "New draft event",
            ),
            Stage(
                "switch to UTC time",
                ("Local time", "UTC", "New York", "Berlin", "Tokyo", "Auto timezone"),
                "UTC",
            ),
        ),
    ),
)
