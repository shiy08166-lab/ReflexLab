"""Offline checks for the optional trial. No app, account or credentials needed."""

import contextlib
import io
import json
import os
from pathlib import Path
import plistlib
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from desktop import trial_runtime
from reflexlab.models import Stopped
from reflexlab.tasks import TASKS
from reflexlab.trial_demo import local_demo, provider_demo

if sys.platform != "win32":
    from reflexlab import trial_setup as setup
    from reflexlab.desktop import host_lock
    from reflexlab.desktop_bridge import main, TOOLS


SAMPLE = {
    "method": "cloud",
    "consent": "one-sample",
    "workspace": "token-plan",
    "deepseek": "dummy-planner",
    "qwen": "dummy-chooser",
}


class TrialDemoTests(unittest.TestCase):
    def test_offline_default_never_needs_cloud(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            patch("reflexlab.trial_demo.model_pair", side_effect=AssertionError),
        ):
            result = local_demo()
        self.assertEqual((result["passed"], result["total"]), (4, 4))
        self.assertEqual((result["verified"], result["steps"]), (12, 12))

    def test_consent_keys_and_workspace_are_checked_before_the_first_request(self):
        for invalid in (
            {"consent": None},
            {"workspace": ""},
            {"workspace": "foo.example"},
            {"workspace": "a/b"},
            {"workspace": "https://example.org"},
            {"deepseek": " "},
            {"qwen": "bad\nheader"},
            {"deepseek": "d" * 513},
        ):
            client = Mock()
            with self.subTest(invalid=invalid), self.assertRaises(Stopped):
                provider_demo(SAMPLE | invalid, client)
            client.post.assert_not_called()

    def test_one_planner_and_at_most_three_decisions_with_separate_keys(self):
        stages = TASKS[0].stages

        def response(body):
            reply = Mock()
            reply.json.return_value = body
            return reply

        for workspace in ("token-plan", "ws-abc123"):
            client = Mock()
            plan = json.dumps([stage.reference_intent for stage in stages])
            responses = [response({"choices": [{"message": {"content": plan}}]})]
            for stage in stages:
                choice = "C" + str(stage.labels.index(stage.correct_label) + 1)
                responses.append(
                    response(
                        {"answers": {"button": {"choice": choice, "confidence": 0.98}}}
                    )
                )
            client.post.side_effect = responses
            result = provider_demo(SAMPLE | {"workspace": workspace}, client)
            self.assertEqual(result["verified"], 3)
            self.assertEqual(result["passed"], 1)
            self.assertEqual(client.post.call_count, 4)
            for index, call in enumerate(client.post.call_args_list):
                url = (
                    "https://api.deepseek.com/chat/completions"
                    if index == 0
                    else f"https://{workspace}.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/systemone"
                )
                self.assertEqual(call.args, (url,))
                token = SAMPLE["deepseek" if index == 0 else "qwen"]
                self.assertEqual(
                    call.kwargs["headers"], {"Authorization": "Bearer " + token}
                )
                payload = call.kwargs["json"]
                self.assertNotIn("dummy-", json.dumps([result, payload]))
                if index == 0:
                    self.assertIn(TASKS[0].goal, payload["messages"][0]["content"])
                    self.assertEqual(payload["model"], "deepseek-flash")
                else:
                    self.assertEqual(payload["model"], "decision-model")
                    self.assertEqual(
                        payload["state"], stages[index - 1].reference_intent
                    )
                    self.assertEqual(set(payload), {"model", "state", "questions"})

    def test_failed_request_is_not_retried_or_echoed(self):
        client = Mock()
        client.post.side_effect = RuntimeError(SAMPLE["deepseek"])
        with self.assertRaises(Stopped) as error:
            provider_demo(SAMPLE, client)
        self.assertNotIn(SAMPLE["deepseek"], str(error.exception))
        self.assertEqual(client.post.call_count, 1)


@unittest.skipIf(sys.platform == "win32", "macOS browser host requires POSIX locks")
class TrialSetupTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(os.umask, os.umask(0o077))
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        home = Path(self.temp.name)
        self.root = home / setup.SUPPORT
        self.resources = (
            home / "Empty Applications/ReflexLab Trial.app/Contents/Resources"
        )
        self.resources.mkdir(parents=True)
        (self.resources / "settings.json").write_text('{"trial":true}')
        home_patch = patch.object(Path, "home", return_value=home)
        home_patch.start()
        self.addCleanup(home_patch.stop)

    def action(self, method, **params):
        return setup.handle(self.resources, self.root, dict(method=method, **params))[
            "result"
        ]

    def test_setup_error_returns_only_a_status_code(self):
        output = io.StringIO()
        message = io.TextIOWrapper(io.BytesIO(json.dumps(SAMPLE).encode()))
        with (
            patch("sys.stdin", message),
            contextlib.redirect_stdout(output),
            patch(
                "reflexlab.trial_demo.cloud_demo",
                side_effect=RuntimeError(SAMPLE["qwen"]),
            ),
        ):
            setup.setup(self.resources, self.root)
        self.assertEqual(json.loads(output.getvalue()), {"result": "cloudFailed"})
        self.assertFalse(self.root.exists())
        self.assertFalse(any(tool["name"] == "reflexlab_cloud" for tool in TOOLS))

    def test_no_automatic_registration_or_overwrite(self):
        target = setup.host_file(self.root, True)
        self.assertEqual(self.action("inspect"), "notConfigured")
        self.assertFalse(target.exists())
        self.assertFalse(self.root.exists())
        target.parent.mkdir(parents=True)
        before = '{"path":"/different/installation"}'
        target.write_text(before)
        self.assertEqual(self.action("regular"), "hostConflict")
        self.assertEqual(target.read_text(), before)
        self.assertFalse((self.root / "browser.json").exists())

    def test_rejects_linked_or_misplaced_hosts(self):
        self.assertEqual(self.action("regular"), "regular")
        target = setup.host_file(self.root, True)
        saved = target.with_suffix(".bak")
        target.rename(saved)
        target.symlink_to(saved)
        self.assertEqual(self.action("regular"), "hostConflict")
        self.assertEqual(self.action("inspect"), "notConfigured")
        for root in ("/Volumes/Trial", "/private/AppTranslocation/Trial"):
            with self.subTest(root=root):
                self.assertEqual(
                    setup.handle(Path(root), self.root, {"method": "codex"})["result"],
                    "moveFirst",
                )

    def test_browser_choice_preserves_profiles_and_rejects_inactive_host(self):
        app = self.resources.parent.parent.parent / "Trial Browser.app"
        program = app / "Contents/MacOS" / setup.BROWSER
        program.parent.mkdir(parents=True)
        program.touch(mode=0o755)
        info = app / "Contents/Info.plist"
        info.write_bytes(plistlib.dumps({"CFBundleIdentifier": "unrelated"}))
        with self.assertRaises(Stopped):
            self.action("dedicated", app=str(app))
        info.write_bytes(
            plistlib.dumps(
                {
                    "CFBundleIdentifier": "com.google.chrome.for.testing",
                    "CFBundleExecutable": setup.BROWSER,
                }
            )
        )
        self.assertEqual(self.action("dedicated", app=str(app)), "dedicated")
        self.assertEqual(self.action("inspect"), "dedicated")
        self.assertTrue(setup.browser_settings(self.resources, self.root)["catalog"])
        self.assertFalse(setup.host_file(self.root, True).exists())
        with host_lock(self.root):
            self.assertEqual(self.action("regular"), "browserBusy")
        self.assertEqual(self.action("regular"), "regular")
        self.assertEqual(self.action("inspect"), "regular")
        self.assertFalse(setup.browser_settings(self.resources, self.root)["catalog"])
        with patch("reflexlab.desktop_bridge.native", return_value=0) as native:
            self.assertEqual(main(self.resources, "host", [], root=self.root), 2)
            native.assert_not_called()
            self.assertEqual(
                main(self.resources, "regular-host", [], root=self.root), 0
            )
        self.assertEqual(self.action("dedicated", app=str(app)), "dedicated")
        self.assertEqual(main(self.resources, "regular-host", [], root=self.root), 2)

    def test_codex_never_replaces_existing_settings(self):
        with (
            patch.object(setup, "find_codex", return_value="/sample/codex"),
            patch.object(setup.subprocess, "run") as run,
        ):
            run.return_value = Mock(returncode=0)
            self.assertEqual(self.action("codex"), "registered")
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][2], "get")
            run.return_value = Mock(returncode=1, stderr=b"configuration unreadable")
            self.assertEqual(self.action("codex"), "setupFailed")
            self.assertEqual(run.call_count, 2)
            missing = Mock(
                returncode=1, stderr=b"No MCP server named 'reflexlab-trial' found"
            )
            run.side_effect = [missing, Mock(returncode=0), Mock(returncode=0)]
            self.assertEqual(self.action("codex"), "codex")
            self.assertEqual(
                run.call_args_list[-2].args[0][1:],
                [
                    "mcp",
                    "add",
                    "reflexlab-trial",
                    "--",
                    str(self.resources / "reflexlab-mcp"),
                ],
            )


class TrialPackagingTests(unittest.TestCase):
    def test_runtime_only_includes_runtime_files_and_notices(self):
        self.assertEqual(
            trial_runtime.runtime_path("python/install/bin/python3.11"),
            Path("runtime/bin/python3.11"),
        )
        self.assertEqual(
            trial_runtime.runtime_path("python/licenses/notice"),
            Path("Notices/Python/notice"),
        )
        for path in (
            "python/build/example",
            "python/install/lib/python3.11/site-packages/other.py",
            "python/install/lib/python3.11/__pycache__/file.pyc",
        ):
            self.assertIsNone(trial_runtime.runtime_path(path))
        for path in ("../../../outside", "/absolute/path", "directory\\file", ""):
            with self.assertRaises(ValueError):
                trial_runtime.runtime_path(path)

    def test_inputs_must_match_the_entire_lock(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            wheel = root / "sample.whl"
            wheel.write_bytes(b"locked contents")
            lock = root / "requirements.txt"
            lock.write_text(
                "example==1 --hash=sha256:" + trial_runtime.digest(wheel) + "\n"
            )
            with patch.object(trial_runtime, "LOCK", lock):
                self.assertEqual(
                    trial_runtime.checked_wheels(root), [("example==1", wheel)]
                )
                wheel.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    trial_runtime.checked_wheels(root)
                wheel.unlink()
                with self.assertRaises(ValueError):
                    trial_runtime.checked_wheels(root)
