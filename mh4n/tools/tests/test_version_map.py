"""Regression checks for regional data relocation; synthetic instructions only."""
import pathlib
import struct
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import version_map


class RegionalRelocationTest(unittest.TestCase):
    def test_unchanged_layout_preserves_identity(self):
        image = version_map.Image(0x1000, struct.pack("<II", 0xE1A00000, 0xE12FFF1E), 0x1008,
                                  (0x3000, 0x3100), (0x3000, 0x3100), ((0x3000, 0x3100, 0x3100),))
        shifts, report = version_map.build_shifts(
            image, image, [version_map.Function(0x1000, 8, False)], [(0x1000, 0x1000)])
        self.assertEqual(report["mapped"], 1)
        self.assertEqual(shifts.translate(0x1000), 0x1000)

    def test_large_move_requires_explicit_window(self):
        def image(data):
            code = struct.pack("<III", 0xE59F0000, 0xE12FFF1E, data)
            return version_map.Image(0x1000, code, 0x100C, (data, data + 0x100),
                                     (data, data + 0x100), ((data, data + 0x100, data + 0x100),))

        src, dst = image(0x30000), image(0x50000)
        functions = [version_map.Function(0x1000, 12, False)]
        anchors = [(0x1000, 0x1000)]
        old_code, old_data = version_map.MAX_POINTER_DELTA, version_map.MAX_DATA_DELTA
        try:
            version_map.MAX_POINTER_DELTA = version_map.MAX_DATA_DELTA = 0x10000
            with self.assertRaisesRegex(ValueError, "pointer window"):
                version_map.build_shifts(src, dst, functions, anchors)
            version_map.MAX_POINTER_DELTA = version_map.MAX_DATA_DELTA = 0x40000
            shifts, report = version_map.build_shifts(src, dst, functions, anchors)
            self.assertEqual(report["mapped"], 1)
            self.assertEqual(shifts.translate(0x30000), 0x50000)
            self.assertEqual(shifts.translate(0x1000), 0x1000)
            self.assertIsNotNone(shifts.data)
        finally:
            version_map.MAX_POINTER_DELTA, version_map.MAX_DATA_DELTA = old_code, old_data


if __name__ == "__main__":
    unittest.main()
