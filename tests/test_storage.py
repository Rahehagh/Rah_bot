import json
import tempfile
import unittest
from pathlib import Path

from storage import atomic_write_json, load_json


class JsonStorageTests(unittest.TestCase):
    def test_missing_file_returns_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            self.assertEqual(load_json(path, {"safe": True}), {"safe": True})

    def test_round_trip_unicode_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            expected = {"message": "راه حق", "enabled": True}
            atomic_write_json(path, expected)
            self.assertEqual(load_json(path, {}), expected)

    def test_corrupt_file_returns_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(load_json(path, []), [])

    def test_write_creates_parent_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "state.json"
            atomic_write_json(path, {"ok": 1})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"ok": 1})


if __name__ == "__main__":
    unittest.main()
