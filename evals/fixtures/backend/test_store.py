import unittest

from store import display, names


class StoreTests(unittest.TestCase):
    def test_display(self):
        self.assertEqual(display(" tea "), "tea")

    def test_products(self):
        self.assertEqual(names(), ["tea"])
