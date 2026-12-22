"""Run the same candidate-selection loop in memory and on a macOS fixture."""

from .models import LocalRanker, Stopped, now
from .providers import Qwen
from .runner import run_workflows


class Memory:
    def set_status(self, value):
        pass

    def show_choices(self, candidates, display_label):
        self.visible = {c.id for c in candidates}
        return now()

    def click_choice(self, choice):
        if choice not in self.visible:
            raise Stopped("Unknown control")
        return choice, now()


class Reader:
    def __init__(self, fixture, decision):
        self.fixture = fixture
        self.decision = decision
        self.model = decision.model

    def choose(self, intent, candidates):
        ui = self.fixture
        if hasattr(ui, "read_ax"):
            ui.seen = ui.read_ax()
            if [r["label"] for r in ui.seen] != [c.label for c in candidates]:
                raise Stopped("Accessibility labels changed")
            ui.targets = {c.id: r for c, r in zip(candidates, ui.seen)}
        return self.decision.choose(intent, candidates)


def workflow(args, cloud):
    if args.mode == "native":
        from .native import AXFixture

        ui = AXFixture()
    else:
        ui = Memory()
    try:
        decision = Reader(ui, Qwen(cloud) if cloud else LocalRanker())
        return run_workflows(
            ui,
            decision,
            cloud,
            args.repeats,
            args.threshold,
            args.seed,
            paired=True,
            exact=not (cloud or args.lexical),
        )
    finally:
        if args.mode == "native":
            ui.close()
            ui.loop.close()
