"""Offline checks for public catalog tasks. Live stores are never contacted in CI."""

from dataclasses import replace
import unittest

from reflexlab.catalog import Goal, on_origin, query_seen, same_product
from reflexlab.catalog_locator import matches, normalize, unique
from reflexlab.models import Stopped

SITE = "https://catalog.example"
TASK = Goal(SITE + "/books", "robot", "In print", "Planet A")


def link(index, text, path="/item", *, ax=None):
    return dict(
        index=index,
        text=text,
        label=ax if ax is not None else text,
        href=SITE + path,
        firstLine=text.split("\n")[0],
    )


class CatalogChecks(unittest.TestCase):
    def test_start(self):
        self.assertEqual(TASK.validate(), SITE)
        for url in (
            "http://catalog.example",
            "https://user@catalog.example/",
            "https://catalog.example:443",
            "https://localhost/",
            "https://127.0.0.1/",
            "https://private.local/",
            SITE + "?q=x",
            SITE + "#private",
        ):
            with self.subTest(url=url), self.assertRaises(Stopped):
                replace(TASK, start=url).validate()

    def test_input(self):
        for text in ("", " ", "A\nB", "A" * 182, "https://example.org", "a@b.test"):
            with self.subTest(text=text), self.assertRaises(Stopped):
                replace(TASK, query=text).validate()

    def test_query_match(self):
        self.assertTrue(query_seen(SITE + "/find?query=a+b", "A B"))
        self.assertTrue(query_seen(SITE + "/search/C%2B%2B", "C++"))
        self.assertFalse(query_seen(SITE + "/search?query=robots", "robot"))

    def test_single_wildcard_needs_confirmation(self):
        url = SITE + "/results?q=robot%2A"
        self.assertFalse(query_seen(url, "robot"))
        self.assertTrue(query_seen(url, "robot", displayed=True))
        for query in ("rob", "robotics", "robot**"):
            self.assertFalse(query_seen(url, query, displayed=True))
        self.assertFalse(query_seen(url + "*", "robot", displayed=True))
        self.assertFalse(query_seen(SITE + "/results/robot*", "robot", displayed=True))

    def test_detail_query_must_identify_the_chosen_item(self):
        item = SITE + "/detail?id=5"
        self.assertTrue(same_product(item + "&lang=en", item))
        self.assertFalse(same_product(SITE + "/detail?id=6", item))
        self.assertFalse(same_product(SITE + "/detail", item))

    def test_detail_needs_its_original_host_and_path(self):
        self.assertTrue(same_product(SITE + "/item/?view=1", SITE + "/item"))
        for wrong in (
            SITE + "/item2",
            SITE + ".elsewhere.org/item",
            "http://catalog.example/item",
        ):
            self.assertFalse(same_product(wrong, SITE + "/item"))
        self.assertFalse(on_origin(SITE + ".elsewhere.org/", SITE))

    def test_label_boundaries(self):
        self.assertTrue(matches("filter", "  IN PRINT (12,509)", "In print"))
        self.assertFalse(matches("filter", "Not in print", "In print"))
        self.assertTrue(matches("search", "Search catalog", "robot"))
        self.assertFalse(matches("search", "Research notes", "robot"))
        self.assertEqual(normalize("Ｓｅａｒｃｈ   Books"), "search books")

    def test_duplicates_are_not_a_license_to_guess(self):
        same = link(1, "Planet A")
        other = link(2, "Planet A", "/other")
        self.assertIsNone(unique("detail", "Planet A", [same, other]))
        self.assertIsNone(unique("filter", "Planet A", [same, other]))
        self.assertIsNone(unique("detail", "Planet", [same]))
        self.assertEqual(
            unique("detail", "Planet A", [same, link(3, "Planet A")]), same
        )

    def test_visible_first_line_and_computed_name(self):
        item = link(5, "Planet A\nTwo formats")
        self.assertEqual(unique("detail", "Planet A", [item]), item)
        named = link(9, "LP", ax="Large print")
        self.assertEqual(unique("filter", "Large print", [named]), named)
        self.assertIsNone(unique("filter", "LP", [named]))
