"""Windows preview contracts. The bridge and localization tests also run on POSIX."""

import io
import json
import os
from pathlib import Path
from string import Formatter
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from desktop.windows import host
from desktop.windows.entry import main
from desktop.windows.profiles import PRESETS, grant_request
from desktop.windows.strings import (
    STRINGS,
    LANGUAGES,
    saved_language,
    remember_language,
)
from reflexlab.desktop import host_lock, HOST
from reflexlab.desktop_bridge import read_native, rpc
from reflexlab.models import Stopped
from reflexlab.shopping import parse_goal
from reflexlab.trial_models import model_pair, InvalidModel


class Languages(unittest.TestCase):
    def test_catalog_and_placeholders(self):
        def fields(text):
            return sorted(k for _, k, _, _ in Formatter().parse(text) if k)

        self.assertEqual(list(LANGUAGES), ["en", "zh-Hans", "zh-Hant", "ja", "es"])
        for labels in STRINGS.values():
            self.assertEqual(labels.keys(), STRINGS["en"].keys())
            for key, value in labels.items():
                self.assertEqual(fields(value), fields(STRINGS["en"][key]))
                self.assertTrue(value.strip())

    def test_same_goals_without_hidden_defaults(self):
        for labels in STRINGS.values():
            for store in ("apple", "sanmin"):
                expected = parse_goal(STRINGS["en"][store])
                self.assertEqual(
                    parse_goal(labels[store], include_defaults=True), expected
                )

    def test_numbered_products_and_omitted_choices(self):
        for goal in (
            "Busca iPhone 16 en Apple",
            "Appleで「iPhone 16」を検索してください",
        ):
            plan = parse_goal(goal, include_defaults=True)
            self.assertEqual((plan["query"], plan["count"]), ("iPhone 16", 1))
        for goal in (
            "Busca en Apple iPhone 16 y abre el resultado",
            "AppleでiPhone 16を検索し、詳細を開く",
        ):
            self.assertEqual(
                parse_goal(goal, include_defaults=True)["defaults"], ["filter", "open"]
            )
        for goal in (
            "Buscar libros en Sanmin y filtrar por libros en otros idiomas y abrir el décimo resultado",
            "三民書局で本を検索し、洋書で絞り込み、１０番目の結果を開いてください",
        ):
            plan = parse_goal(goal, include_defaults=True)
            self.assertEqual((plan["category"], plan["position"]), ("外文書", 10))
            self.assertNotIn("defaults", plan)

    def test_reject_unknown_actions_wrong_store_and_bad_ordinals(self):
        for goal in (
            "Busca iPhone en Apple y compra el primer resultado",
            "Busca en Apple iPhone y abre el resultado 11",
            "Busca en Apple iPhone y filtra por descuentos",
            "Busca un libro en Sanmin, filtra por accesorios",
            "Busca un libro en Sanmin, abre el último resultado",
            "Busca en Apple iPhone y abre el resultado en Sanmin",
            "AppleでiPhoneを検索し、アカウントにログイン",
            "AppleでiPhoneを検索し、十一番目の結果を開く",
            "AppleでiPhoneを検索し、0番目の結果を開く",
            "AppleでiPhoneを検索し、洋書で絞り込み",
            "三民書局で本を検索し、購入",
            "Appleでhttps://example.orgを検索",
        ):
            with self.subTest(goal=goal), self.assertRaises(Stopped):
                parse_goal(goal)

    def test_preference_stores_a_language_code_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.assertEqual(saved_language(root), "en")
            remember_language(root, "ja")
            self.assertEqual(saved_language(root), "ja")
            with self.assertRaises(ValueError):
                remember_language(root, "unexpected")
            (root / "language.txt").write_bytes(b"\xff")
            self.assertEqual(saved_language(root), "en")


class Registry:
    """An isolated HKCU stand-in. Never change the local Chrome registration."""

    HKEY_CURRENT_USER = object()
    REG_SZ = 1

    def __init__(self):
        self.data = None
        self.other = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def OpenKey(self, user, name):
        assert user is self.HKEY_CURRENT_USER and name == host.REGISTRY
        if not self.data:
            raise FileNotFoundError
        return self

    def CreateKey(self, user, name):
        assert user is self.HKEY_CURRENT_USER and name == host.REGISTRY
        return self

    def SetValueEx(self, key, name, _, kind, path):
        assert key is self and name == ""
        self.data = (path, kind)

    def QueryValueEx(self, key, name):
        assert key is self and name == ""
        return self.data

    def QueryInfoKey(self, key):
        return 0, int(bool(self.data)) + self.other, 0

    def DeleteKey(self, user, name):
        self.OpenKey(user, name)
        self.data = None


class Registration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "ReflexLab's 日本語"
        self.folder.mkdir()
        (self.folder / host.BRIDGE).touch()
        self.engine = host.desktop(Path(temp.name) / "state")
        self.path = self.engine.root / (HOST + ".json")
        self.registry = Registry()

    def register(self, remove=False):
        host.register(self.engine, self.folder, remove=remove, registry=self.registry)

    def test_explicit_and_reversible(self):
        self.assertFalse(self.path.exists())
        self.register()
        self.register()
        self.assertEqual(self.registry.data, (str(self.path), 1))
        manifest = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["allowed_origins"], [host.ORIGIN])
        self.assertEqual(manifest["path"], str(self.folder / host.BRIDGE))
        self.assertIn("ReflexLab''s 日本語", host.mcp_command(self.folder))
        self.register(True)
        self.register(True)
        self.assertIsNone(self.registry.data)
        self.assertFalse(self.path.exists())

    def test_refuse_another_install_and_an_active_browser(self):
        self.registry.data = ("Other installation", 1)
        for remove in (False, True):
            with self.assertRaises(Stopped):
                self.register(remove)
        self.assertFalse(self.path.exists())
        self.assertEqual(self.registry.data, ("Other installation", 1))
        self.registry.data = None
        with host_lock(self.engine.root), self.assertRaises(BlockingIOError):
            self.register()
        self.register()
        self.registry.other = 1
        with self.assertRaises(Stopped):
            self.register(True)
        self.registry.other = 0
        self.path.write_text("{}", encoding="utf-8")
        with self.assertRaises(Stopped):
            self.register(True)
        self.assertTrue(self.path.exists())

    def test_only_approved_transports_and_tools(self):
        self.assertEqual(main(["chrome-extension://unexpected/"]), 2)
        self.assertEqual(main([host.ORIGIN, "--mcp"]), 2)
        with self.assertRaises(Stopped):
            self.engine.request("run", goal=STRINGS["en"]["apple"])
        for method, args in (
            ("drag", dict(goal="x")),
            ("arm_models", {}),
            ("shop", dict(goal="x", plannerKey="x")),
        ):
            packet = dict(
                jsonrpc="2.0",
                id=1,
                method="tools/call",
                params=dict(name="reflexlab_" + method, arguments=args),
            )
            self.assertEqual(
                rpc(self.engine, packet, tools=host.WINDOWS_TOOLS)["error"]["code"],
                -32602,
            )
        self.assertFalse(self.engine.path.exists())
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(Stopped):
            host.desktop()


class Profiles(unittest.TestCase):
    def test_default_and_custom_role_mapping(self):
        request = grant_request(
            {k: (*v, "test-only") for k, v in PRESETS.items()}, client="mcp"
        )
        models = model_pair(request, consent="one-task")
        self.assertEqual([m.protocol for m in models], ["deepseek", "qwen"])
        self.assertEqual(request["policy"], "adaptive")
        request = grant_request(
            dict(
                planner=("http://localhost:8001/v1", "my-plan", ""),
                decision=("https://example.org/v1", "my-choice", "test-only"),
            ),
            client="desktop",
            adaptive=False,
        )
        self.assertEqual(request["policy"], "serial")
        planner, chooser = model_pair(request, consent="one-task")
        self.assertTrue(planner.url.endswith("/v1/chat/completions"))
        self.assertEqual(chooser.protocol, "chat")
        request.update(plannerKey="never-send")
        with self.assertRaises(InvalidModel):
            model_pair(request, consent="one-task")


class Bridge(unittest.TestCase):
    def test_partial_frame_reads(self):
        class Split(io.BytesIO):
            def read(self, n):
                return super().read(min(n, 2))

        body = '{"label":"蘋果"}'.encode("utf-8")
        stream = Split(struct.pack("<I", len(body)) + body)
        self.assertEqual(read_native(stream), dict(label="蘋果"))
        self.assertIsNone(read_native(stream))
        with self.assertRaises(ValueError):
            read_native(Split(struct.pack("<I", len(body)) + body[:-1]))

    def test_two_process_communication(self):
        subprocess.run(
            [sys.executable, "-m", "desktop.windows.smoke"], timeout=45, check=True
        )


if __name__ == "__main__":
    unittest.main()
