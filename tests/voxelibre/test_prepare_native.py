import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("prepare_native", Path(__file__).resolve().parents[2] / "scripts" / "prepare_native.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class NativePatchTests(unittest.TestCase):
    def test_replace(self):
        self.assertEqual(module.replace_once("a old b", "old", "new"), "a new b")

    def test_idempotent_with_nested_anchor(self):
        self.assertEqual(module.replace_once("prefix old", "old", "prefix old"), "prefix old")

    def test_reject_missing_or_duplicate(self):
        for text in ("missing", "old old"):
            with self.assertRaises(ValueError):
                module.replace_once(text, "old", "new")
