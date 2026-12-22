"""English CLI. No network or desktop access by default."""

import argparse
import asyncio
import json
import os
import sys
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

from .core import workflow
from .metrics import describe
from .models import Stopped
from .providers import Cloud


def parser():
    p = argparse.ArgumentParser(prog="reflexlab", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("compare", help="Compare two reports from the same protocol")
    c.add_argument("reports", nargs=2, type=Path)
    b = sub.add_parser("bench", help="Run a benchmark and write a JSON report")
    b.add_argument(
        "mode", nargs="?", default="offline", choices=["offline", "native", "web"]
    )
    b.add_argument("--site", choices=["books", "apple-us", "sanmin"])
    b.add_argument("--browser", choices=["chromium", "chrome"], default="chromium")
    b.add_argument(
        "--live", action="store_true", help="Allow clicks in the macOS fixture"
    )
    b.add_argument(
        "--cloud",
        action="store_true",
        help="Send benchmark text to paid model endpoints",
    )
    b.add_argument(
        "--warm",
        action="store_true",
        help="Preheat Sanmin with one HEAD request per task",
    )
    b.add_argument("--repeats", type=int, default=1, choices=range(1, 6))
    b.add_argument("--seed", type=int, default=1729)
    b.add_argument(
        "--lexical",
        action="store_true",
        help="Use paraphrased goals instead of the exact-label smoke test",
    )
    b.add_argument("--threshold", type=float, default=0.8)
    b.add_argument("--out", type=Path)
    return p


async def browser_run(args, cloud):
    from playwright.async_api import async_playwright

    from . import english, store

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            channel="chrome" if args.browser == "chrome" else None, headless=True
        )
        try:
            if args.site == "sanmin":
                return await store.run(browser, cloud, args.warm)
            return await english.run(browser, args.site)
        finally:
            await browser.close()


def measure(data, protocol):
    mode = protocol["mode"]
    if mode == "web":
        rows = data["steps"]
        attempted = data.get("tasks", [dict(ok=data["status"] == "finished")])
        successes = sum(t["ok"] for t in attempted)
        expected = 4 if protocol["site"] == "sanmin" else 1
        complete = data["status"] == "finished"
        passed = sum(s["ok"] for s in rows)
    else:
        rows = data["stages"]
        successes = sum(t["success"] for t in data["tasks"])
        expected = data["expected_tasks"]
        complete = data["completed"]
        passed = sum(s["success"] for s in rows)
    return dict(
        completed=complete,
        tasks_ok=successes,
        tasks_expected=expected,
        steps_ok=passed,
        steps_expected=3 * expected,
        attempted_latency=describe(r["elapsed_ms"] for r in rows),
    )


def compare(paths):
    a, b = [json.loads(path.read_text(encoding="utf8")) for path in paths]
    if a["protocol"] != b["protocol"] or a["protocol"].get("version") != 1:
        raise ValueError(
            "Different protocols. Match mode, site, seed, repeats and settings."
        )
    left, right = [measure(d["run"], d["protocol"]) for d in (a, b)]
    if any(
        not s["completed"]
        or s["attempted_latency"]["n"] != s["steps_expected"]
        or s["tasks_ok"] != s["tasks_expected"]
        or s["steps_ok"] != s["steps_expected"]
        for s in (left, right)
    ):
        raise ValueError("For a timing comparison both reports must verify every task.")
    return dict(
        baseline=left,
        candidate=right,
        delta_ms={
            k: round(right["attempted_latency"][k] - left["attempted_latency"][k], 3)
            for k in ["mean_ms", "p95_ms"]
        },
    )


def save(path, report):
    text = json.dumps(report, indent=2, allow_nan=False, ensure_ascii=False)
    for name in ["DEEPSEEK_API_KEY", "QWEN_API_KEY"]:
        secret = os.getenv(name, "").strip()
        if secret and (
            secret in text or json.dumps(secret, ensure_ascii=False)[1:-1] in text
        ):
            raise Stopped("Report contains a credential. Refusing to write.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as f:
        f.write(text + "\n")


def main():
    p = parser()
    a = p.parse_args()
    try:
        if a.command == "compare":
            print(json.dumps(compare(a.reports), indent=2))
            return 0
        if a.mode == "web":
            a.site = a.site or "books"
        if a.lexical and (a.cloud or a.mode == "web"):
            p.error("--lexical is a local fixture baseline")
        if a.live != (a.mode == "native"):
            p.error("Use --live only with native. It is required there.")
        if a.mode == "native" and sys.platform != "darwin":
            p.error("Native mode requires macOS.")
        if a.site and a.mode != "web":
            p.error("--site requires web")
        if a.warm and a.site != "sanmin":
            p.error("--warm requires web --site sanmin")
        if a.mode == "web" and (a.repeats != 1 or a.seed != 1729 or a.threshold != 0.8):
            p.error("Web tasks use fixed settings")
        if a.cloud and a.site in ("books", "apple-us"):
            p.error("English sites use local rules only")
        if not 0 <= a.threshold <= 1:
            p.error("Threshold must be between zero and one")
        path = a.out or Path("reports") / datetime.now(timezone.utc).strftime(
            "%Y%m%dT%H%M%S-%fZ-" + a.mode + ".json"
        )
        if path.exists():
            p.error("Output already exists")
        protocol = dict(
            version=1,
            mode=a.mode,
            lexical=a.lexical,
            site=a.site,
            seed=a.seed,
            repeats=a.repeats,
            threshold=a.threshold,
            cloud=a.cloud,
            warm=a.warm,
            browser=a.browser if a.site else None,
        )
        with ExitStack() as stack:
            cloud = None
            if a.cloud:
                import httpx

                cloud = Cloud(
                    stack.enter_context(
                        httpx.Client(
                            timeout=30, follow_redirects=False, trust_env=False
                        )
                    )
                )
            data = (
                asyncio.run(browser_run(a, cloud))
                if a.mode == "web"
                else workflow(a, cloud)
            )
            summary = measure(data, protocol)
            save(
                path,
                dict(
                    protocol=protocol,
                    summary=summary,
                    requests=cloud.counts if cloud else {},
                    run=data,
                ),
            )
        print(json.dumps(summary, indent=2))
        print("Report:", path)
        return 0 if summary["completed"] else 1
    except ImportError as e:
        p.error(
            "Missing optional dependency: "
            + str(e.name)
            + ". See the installation guide."
        )
    except (ValueError, Stopped, PermissionError) as e:
        p.error(str(e))
    except Exception as e:
        p.error(
            type(e).__name__
            + " during benchmark. Check browser installation, permissions and report format."
        )


if __name__ == "__main__":
    sys.exit(main())
