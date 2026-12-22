"""A bounded, provider-neutral PR workflow. No merge capability."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .metrics import describe
from .models import Stopped, now

STEPS = ("branch", "commit", "push", "pull_request")


class Planner(Protocol):
    def plan(self, goal: str) -> tuple[str, ...]: ...


class RulePlanner:
    def plan(self, goal):
        if goal != "open-pr":
            raise Stopped("Unsupported goal")
        return STEPS


@dataclass(frozen=True)
class Request:
    repo: str
    base: str
    head: str
    title: str
    body: str


def require(condition, message):
    if not condition:
        raise Stopped(message)


def check_pr(pr, request, revision, base_sha):
    require(pr.get("state") == "open" and pr.get("merged") is False, "PR not open")
    require(
        pr.get("base") == request.base and pr.get("head") == request.head,
        "Unexpected PR branches",
    )
    require(
        pr.get("base_sha") == base_sha and pr.get("head_sha") == revision,
        "Unexpected PR commits",
    )
    number = pr.get("number")
    require(
        type(number) is int
        and number > 0
        and pr.get("url") == f"https://github.com/{request.repo}/pull/{number}",
        "Wrong repository",
    )
    return number


def run_agent(actions, report, planner=None):
    """Measure each verified transition once. Fail closed on an unexpected plan."""
    planner = planner or RulePlanner()
    result = dict(
        status="running",
        planner=type(planner).__name__,
        steps=[],
        expected=4,
        timing="Monotonic ms through verification, excluding preflight, planning and report writes. Nearest rank P95.",
    )

    def persist():
        tmp = report.with_suffix(".partial")
        tmp.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf8")
        tmp.replace(report)

    try:
        start = now()
        plan = tuple(planner.plan("open-pr"))
        result["planning_ms"] = now() - start
        require(plan == STEPS, "Unsafe plan")
        actions.preflight()
        for name in plan:
            row = dict(step=name, ok=False, evidence={})
            result["steps"].append(row)
            tick = now()
            try:
                getattr(actions, name)(row["evidence"])
                row["ok"] = True
            finally:
                row["elapsed_ms"] = now() - tick
                persist()
        result["status"] = "awaiting_human_review"
    except Exception as exc:
        result.update(status="stopped", error=type(exc).__name__)
        if isinstance(exc, Stopped):
            result["reason"] = str(exc)
    finally:
        steps = result["steps"]
        result.update(
            verified=sum(s["ok"] for s in steps),
            latency=describe(s["elapsed_ms"] for s in steps),
            within_178=sum(s["ok"] and s["elapsed_ms"] <= 178 for s in steps),
        )
        result["workflow_ok"] = result["verified"] == 4
        persist()
    return result


def call(*args, cwd=None, timeout=60):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GH_PROMPT_DISABLED="1")
    return subprocess.run(
        args,
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    ).stdout.strip()


def github_cli(req):
    url = call(
        "gh",
        "pr",
        "create",
        "--repo",
        req.repo,
        "--base",
        req.base,
        "--head",
        req.head,
        "--title",
        req.title,
        "--body",
        req.body,
    )
    obj = json.loads(
        call(
            "gh",
            "pr",
            "view",
            url,
            "--repo",
            req.repo,
            "--json",
            "number,url,state,baseRefName,headRefName,baseRefOid,headRefOid",
        )
    )
    return dict(
        number=obj["number"],
        url=obj["url"],
        state=obj["state"].lower(),
        merged=obj["state"] == "MERGED",
        base=obj["baseRefName"],
        head=obj["headRefName"],
        base_sha=obj["baseRefOid"],
        head_sha=obj["headRefOid"],
    )


def bridge(req):
    """Delegate only PR creation and readback to the trusted calling process."""
    from dataclasses import asdict

    print("REFLEXLAB_PR " + json.dumps(asdict(req)), flush=True)
    return json.loads(sys.stdin.readline(16384))


def safe_files(source, paths):
    require(bool(paths) and len(paths) == len(set(paths)), "Invalid file list")
    data = {}
    for path in paths:
        require(
            bool(
                re.fullmatch(
                    r"[a-zA-Z0-9_][\w-]*(?:/[a-zA-Z0-9_][\w-]*)*\.(?:md|py)", path
                )
            ),
            "Only named Markdown and Python files are supported",
        )
        f = source / path
        require(
            f.resolve() == f and f.is_file() and f.stat().st_size <= 100000,
            "Invalid source",
        )
        raw = f.read_bytes()
        require(
            not re.search(
                r"(?i)/(?:users|home)/|[\w.+-]+@[\w.-]+\.[a-z]{2,}|sk-[\w-]{8,}|github_pat_[a-z0-9_]{10,}|gh[pousr]_[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|bearer [\w.-]{12,}",
                raw.decode(),
            ),
            "Review sensitive content",
        )
        data[path] = raw
    return data


class PullRequestActions:
    def __init__(self, root, request, files, identity, transport, desktop):
        self.root = root
        self.req = request
        self.files = files
        self.identity = identity
        self.transport = transport
        self.desktop = desktop

    def git(self, *args):
        return call("git", *args, cwd=self.root)

    def remote(self, branch):
        raw = self.git("ls-remote", "origin", "refs/heads/" + branch)
        return raw.split()[0] if raw else ""

    def preflight(self):
        r = self.req
        require(
            bool(re.fullmatch(r"[\w-]+/[\w.-]+", r.repo)) and r.base == "main",
            "Invalid destination",
        )
        require(
            bool(re.fullmatch(r"(feature|agent|docs)/[a-z0-9-]+", r.head)),
            "Invalid branch",
        )
        require(
            bool(re.fullmatch(r"[\w+-]+@users\.noreply\.github\.com", self.identity)),
            "Use a GitHub noreply identity",
        )
        require(
            Path(self.git("rev-parse", "--show-toplevel")).resolve() == self.root,
            "Expected repository root",
        )
        urls = {f"https://github.com/{r.repo}.git", "git@" + f"github.com:{r.repo}.git"}
        require(
            self.git("remote", "get-url", "origin") in urls
            and self.git("remote", "get-url", "--push", "--all", "origin") in urls,
            "Remote mismatch",
        )
        require(not self.git("status", "--porcelain"), "Uncommitted changes")
        self.base = self.git("rev-parse", "refs/remotes/origin/main")
        require(self.remote(r.base) == self.base, "Fetch current origin/main first")
        require(not self.remote(r.head), "Remote branch already exists")
        for name in self.files:
            dest = self.root / name
            require(
                dest.resolve() == dest and not dest.exists() and not dest.is_symlink(),
                "Expected new files",
            )
            require(
                not self.git("ls-tree", self.base, "--", name), "File exists on main"
            )

    def branch(self, e):
        self.git("switch", "--no-track", "-c", self.req.head, self.base)
        require(
            self.git("branch", "--show-current") == self.req.head
            and self.git("rev-parse", "HEAD") == self.base,
            "Branch verification failed",
        )
        e.update(app="git", base=self.base, branch=self.req.head)

    def commit(self, e):
        require(
            self.git("branch", "--show-current") == self.req.head
            and not self.git("status", "--porcelain"),
            "Working tree changed",
        )
        for name, data in self.files.items():
            dest = self.root / name
            require(dest.resolve() == dest, "Invalid destination")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(data)
        self.git("add", "--", *self.files)
        self.git("diff", "--cached", "--check")
        require(
            set(self.git("diff", "--cached", "--name-only").splitlines())
            == set(self.files),
            "Index changed",
        )
        for name, data in self.files.items():
            require(
                self.git("rev-parse", ":" + name)
                == self.git("hash-object", "--no-filters", name)
                and (self.root / name).read_bytes() == data,
                "Unexpected staged bytes",
            )
        tree = self.git("write-tree")
        self.git(
            "-c",
            "user.name=ReflexLab contributors",
            "-c",
            "user.email=" + self.identity,
            "commit",
            "-m",
            self.req.title,
        )
        require(
            self.git("rev-parse", "HEAD^{tree}") == tree
            and self.git("rev-parse", "HEAD^") == self.base,
            "Commit mismatch",
        )
        require(
            self.git("log", "-1", "--format=%ae%n%ce").splitlines()
            == [self.identity] * 2,
            "Identity mismatch",
        )
        self.revision = self.git("rev-parse", "HEAD")
        e.update(app="git", files=sorted(self.files), sha=self.revision, tree=tree)

    def push(self, e):
        require(
            self.git("branch", "--show-current") == self.req.head
            and self.git("rev-parse", "HEAD") == self.revision,
            "HEAD changed",
        )
        if self.desktop:
            from .desktop_push import publish

            publish(self.req.repo.split("/")[1], self.req.head, e)
        else:
            self.git("push", "origin", self.revision + ":refs/heads/" + self.req.head)
        t = now()
        actual = ""
        while now() - t < 120000:
            try:
                actual = self.remote(self.req.head)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                # Retry only the read. Never replay a publish on network failure.
                e["read_errors"] = e.get("read_errors", 0) + 1
            if actual:
                break
            time.sleep(2)
        require(actual == self.revision, "Remote SHA mismatch")
        e.update(verified_sha=actual, remote_verify_ms=now() - t)

    def pull_request(self, e):
        pr = self.transport(self.req)
        number = check_pr(pr, self.req, self.revision, self.base)
        e.update(
            number=number,
            url=pr["url"],
            state="open",
            head_sha=self.revision,
            transport=self.transport.__name__,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "head", "title", "body", "identity", "source", "report"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--desktop", action="store_true")
    p.add_argument("--bridge", action="store_true")
    p.add_argument("--execute", action="store_true", required=True)
    p.add_argument("files", nargs="+")
    a = p.parse_args()
    root = Path.cwd().resolve()
    path = Path(a.report).resolve()
    require(
        not path.is_relative_to(root) and not path.exists(),
        "Choose a new report outside the repository",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    files = safe_files(Path(a.source).resolve(), a.files)
    req = Request(a.repo, "main", a.head, a.title, a.body)
    actions = PullRequestActions(
        root, req, files, a.identity, bridge if a.bridge else github_cli, a.desktop
    )
    result = run_agent(actions, path)
    print(result["status"], result.get("reason", ""), result["latency"], flush=True)
    return 0 if result["workflow_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
