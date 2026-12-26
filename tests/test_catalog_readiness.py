"""No browser install is needed for the catalog scheduling checks."""

import unittest
from unittest.mock import AsyncMock, MagicMock

from reflexlab.catalog import search_ready
from reflexlab.catalog_readiness import Readiness, public_item

ORIGIN = "https://catalog.example"


class ReadinessTests(unittest.IsolatedAsyncioTestCase):
    def test_only_plain_content_paths_are_eligible(self):
        self.assertTrue(public_item(ORIGIN, ORIGIN + "/items/green-robot"))
        self.assertTrue(public_item(ORIGIN, ORIGIN + "/books/author/123/"))
        for value in (
            "http://catalog.example/items/123",
            "https://catalog.example.org/items/123",
            "https://user@catalog.example/items/123",
            ORIGIN + "/items/1?q=x",
            ORIGIN + "/items/1#add",
            ORIGIN + "/items/10/edit",
            ORIGIN + "/items/delete-me",
            ORIGIN + "/orders/123",
            ORIGIN + "/items/%2f",
            ORIGIN + "/items/../item/1",
        ):
            with self.subTest(value=value):
                self.assertFalse(public_item(ORIGIN, value))

    async def test_loading_needs_candidate_and_original_query(self):
        page = MagicMock(url=ORIGIN + "/?q=robot%2A")
        page.evaluate = AsyncMock(
            side_effect=["loading", "loading", False, "loading", True]
        )
        readiness = Readiness(page, ORIGIN)
        readiness.actionable = AsyncMock(return_value=True)
        self.assertFalse(await search_ready(page, "robot"))
        kwargs = {"readiness": readiness, "target": ("filter", "In stock")}
        self.assertFalse(await search_ready(page, "robot", **kwargs))
        self.assertFalse(readiness.stats["early"])
        self.assertTrue(await search_ready(page, "robot", **kwargs))
        self.assertTrue(readiness.stats["early"])
        readiness.begin()
        self.assertFalse(readiness.stats["early"])
        self.assertFalse(await search_ready(page, "other", **kwargs))
        self.assertEqual(readiness.actionable.await_count, 2)

    async def test_loading_waits_for_actionable_control_and_stable_url(self):
        page = MagicMock(url=ORIGIN + "/?q=robot")
        page.evaluate = AsyncMock(return_value="loading")
        readiness = Readiness(page, ORIGIN)
        kwargs = {"readiness": readiness, "target": ("detail", "The Robot")}
        readiness.actionable = AsyncMock(return_value=False)
        self.assertFalse(await search_ready(page, "robot", **kwargs))

        async def change(*args):
            page.url = ORIGIN + "/?q=something-else"
            return True

        readiness.actionable.side_effect = change
        self.assertFalse(await search_ready(page, "robot", **kwargs))
        self.assertFalse(readiness.stats["early"])

    async def test_covered_duplicate_is_still_ambiguous(self):
        page = MagicMock()
        row = {"text": "In stock", "actionable": True, "index": 1}
        page.evaluate = AsyncMock(
            return_value=[row, dict(row, index=2, actionable=False)]
        )
        ready = Readiness(page, ORIGIN)
        self.assertFalse(await ready.actionable("filter", "In stock"))
        page.evaluate.return_value = [row]
        self.assertTrue(await ready.actionable("filter", "In stock"))
