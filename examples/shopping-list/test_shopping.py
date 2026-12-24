"""Checks for the shopping list. Run: python3 -m unittest"""
import unittest

from shopping import add, total


class Shopping(unittest.TestCase):
    def test_total_counts_every_apple(self):
        items = []
        add(items, "Bread", 2.50)
        add(items, "Apple", 0.40, 6)
        self.assertAlmostEqual(total(items), 4.90)

    def test_empty_list_costs_nothing(self):
        self.assertEqual(total([]), 0)
