import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import toml_keydiff as tk


class FlattenAndCompareTests(unittest.TestCase):
    def test_nested_keys_are_flattened_and_escaped(self):
        self.assertEqual(
            tk.flatten({"service": {"x/y~z": 1}}),
            {"/service/x~1y~0z": 1},
        )

    def test_added_removed_changed_are_sorted(self):
        changes = tk.compare(
            {"z": 1, "remove": "private-sample", "nested": {"old": True}},
            {"z": 2, "add": "new", "nested": {"old": False}},
        )
        self.assertEqual(
            [(c.kind, c.path) for c in changes],
            [("ADDED", "/add"), ("CHANGED", "/nested/old"),
             ("REMOVED", "/remove"), ("CHANGED", "/z")],
        )

    def test_empty_tables_are_preserved(self):
        self.assertEqual(tk.compare({"group": {}}, {} )[0].path, "/group")

    def test_arrays_are_atomic_and_type_sensitive(self):
        self.assertEqual(len(tk.compare({"a": [1, 2]}, {"a": [1, 3]})), 1)
        self.assertEqual(len(tk.compare({"a": [True]}, {"a": [1]})), 1)
        self.assertEqual(len(tk.compare({"a": True}, {"a": 1})), 1)

    def test_equal_documents_have_no_changes(self):
        self.assertEqual(tk.compare({"a": {"b": "x"}}, {"a": {"b": "x"}}), [])


class CommandLineTests(unittest.TestCase):
    def _run(self, left_text, right_text, *args):
        with tempfile.TemporaryDirectory() as tmp:
            left = Path(tmp) / "left.toml"
            right = Path(tmp) / "right.toml"
            left.write_text(left_text, encoding="utf-8")
            right.write_text(right_text, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(Path(tk.__file__)), *args, str(left), str(right)],
                text=True, capture_output=True, check=False,
            )

    def test_default_output_hides_values_and_diff_returns_one(self):
        result = self._run('[service]\ntoken="old-secret-demo"\n',
                           '[service]\ntoken="new-secret-demo"\n')
        self.assertEqual(result.returncode, 1)
        self.assertIn("CHANGED /service/token", result.stdout)
        self.assertNotIn("secret-demo", result.stdout)
        self.assertNotIn("secret-demo", result.stderr)

    def test_opt_in_shows_values(self):
        result = self._run('[service]\nport=8000\n', '[service]\nport=8001\n', "--show-values")
        self.assertEqual(result.returncode, 1)
        self.assertIn("8000 -> 8001", result.stdout)

    def test_equal_and_invalid_exit_codes(self):
        same = self._run('[a]\nx=1\n', '[a]\nx=1\n')
        self.assertEqual((same.returncode, same.stdout.strip()), (0, "No differences."))
        bad = self._run('not = [valid', '[a]\nx=1\n')
        self.assertEqual(bad.returncode, 2)
        self.assertIn("invalid TOML", bad.stderr)
        self.assertNotIn("not = [valid", bad.stderr)


if __name__ == "__main__":
    unittest.main()
