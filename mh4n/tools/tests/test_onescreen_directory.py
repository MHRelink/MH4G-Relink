import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import onescreen_table


class OneScreenDirectoryTest(unittest.TestCase):
    def test_reads_extracted_game_and_update_directories(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "eng/data").mkdir(parents=True)
            (root / "data").mkdir()
            (root / "eng/data/core_title.arc").write_bytes(b"language")
            (root / "data/core_common.arc").write_bytes(b"romfs-root")
            self.assertEqual(onescreen_table.read_layout_archive(temporary, "eng/data/core_title.arc", "core_title"),
                             b"language")
            self.assertEqual(onescreen_table.read_layout_archive(temporary, "eng/data/core_common.arc", "core_common"),
                             b"romfs-root")
            self.assertIsNone(onescreen_table.read_layout_archive(temporary, "eng/data/missing.arc", "missing"))

    def test_japanese_map_archive_in_extracted_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "data").mkdir()
            (root / "data/v00a00.arc").write_bytes(b"japanese-map")
            self.assertEqual(onescreen_table.read_layout_archive(temporary, "jpn/data/v00a00_map.arc", "v00a00_map"),
                             b"japanese-map")
            self.assertIsNone(onescreen_table.read_layout_archive(temporary, "eng/data/v00a00_map.arc", "v00a00_map"))

    def test_japanese_image_paths_keep_update_priority(self):
        files = {
            ("update.cia", "data/core_common.arc"): b"updated",
            ("base.cci", "data/core_common.arc"): b"base",
            ("base.cci", "data/v00a00.arc"): b"map",
        }
        with patch.object(onescreen_table.romfs_image, "read_file",
                          side_effect=lambda images, path: files.get((images[0], path))):
            self.assertEqual(onescreen_table.read_layout_archive("update.cia", "jpn/data/core_common.arc", "core_common"),
                             b"updated")
            self.assertEqual(onescreen_table.read_layout_archive("base.cci", "jpn/data/v00a00_map.arc", "v00a00_map"),
                             b"map")


if __name__ == "__main__":
    unittest.main()
