"""Instrument the existing Desktop actions and trusted PR bridge."""
from .agent import STEPS, PullRequestActions, RulePlanner, require
from .metrics import describe
from .models import now


class TimedActions(PullRequestActions):
    def preflight(self):
        require(self.desktop, "Desktop mode required")
        super().preflight()
        self.completed = []

    def measure(self, name, action, e):
        start = now()
        plan = tuple(RulePlanner().plan("open-pr"))
        i = len(self.completed)
        require(plan == STEPS and tuple(self.completed) == plan[:i]
                and i < len(plan) and plan[i] == name, "Unexpected transition")
        dispatch = now()
        e["decision_ms"] = dispatch - start
        action(e)
        duration = now() - dispatch
        if name == "push":
            remote = e["remote_verify_ms"]
            e.update(response_ms=duration - remote, remote_ms=remote)
        elif name == "pull_request":
            create, read = self.bridge_times
            require(create >= 0 and read >= 0, "Invalid host timings")
            e.update(create_call_ms=create, read_call_ms=read,
                     response_ms=create, remote_ms=duration)
        else:
            e["response_ms"] = duration
        self.completed.append(name)

    def branch(self, e):
        self.measure("branch", super().branch, e)

    def commit(self, e):
        self.measure("commit", super().commit, e)

    def push(self, e):
        self.measure("push", super().push, e)

    def pull_request(self, e):
        send = self.transport

        def bridge(req):
            reply = send(req)
            self.bridge_times = reply["create_call_ms"], reply["read_call_ms"]
            return reply

        self.transport = bridge
        try:
            self.measure("pull_request", super().pull_request, e)
        finally:
            self.transport = send


def phases(rows):
    return {
        key: describe(row["evidence"][key] for row in rows if key in row["evidence"])
        for key in ("decision_ms", "response_ms", "remote_ms")
    }
