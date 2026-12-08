"""Regression checks for member isolation, font pointers and regional layout geometry."""
from types import SimpleNamespace
import struct
import unittest

from .font import encode_font, parse_font
from .hud import transfer
from .quest import parse as parse_quest
from .resources import Archive, Change, digest


def layout(x, width, reserved=0xDEAD0301):
    data = bytearray(48)
    data[:8] = b"lyt\0\x0c\x07\0\0"
    struct.pack_into("<I", data, 40, 48)
    data.extend(struct.pack("<2I", 2, 0))
    group = len(data)
    data.extend(bytes(0x28))
    struct.pack_into("<I", data, group + 0x1C, reserved)
    struct.pack_into("<2I", data, len(data) - 8, 0, 1)
    sprite = len(data)
    data.extend(bytes(0x6C))
    struct.pack_into("<2f", data, sprite + 0x0C, x, 20)
    struct.pack_into("<2f", data, sprite + 0x18, width, 40)
    struct.pack_into("<2I", data, len(data) - 8, 0xFF, 0)
    struct.pack_into("<I", data, group + 4, len(data))
    data.extend(b"root\0")
    struct.pack_into("<I", data, sprite + 4, len(data))
    data.extend(b"sprite\0")
    return bytes(data), sprite


class ResourceChecks(unittest.TestCase):
    def test_archive_add_replace_and_preserve(self):
        empty = Archive(b"ARC\0\x11\0\0\0\0\0\0\0")
        first = Archive(empty.compose([Change("font", "data/test.arc", "font", 1, b"font-data", None),
                                       Change("text", "data/test.arc", "text", 2, b"jp-text", None)]))
        original_font = first.members["font", 1]
        result = Archive(first.compose([Change("text", "data/test.arc", "text", 2, b"cn-text", digest(b"jp-text"))]))
        self.assertEqual(result.members["font", 1].raw, original_font.raw)
        self.assertEqual(result.members["font", 1].packed, original_font.packed)
        self.assertEqual(result.members["text", 2].raw, b"cn-text")
        with self.assertRaisesRegex(ValueError, "baseline mismatch"):
            first.compose([Change("text", "data/test.arc", "text", 2, b"bad", digest(b"other"))])
        with self.assertRaisesRegex(ValueError, "overlap"):
            first.compose([Change("text", "data/test.arc", "text", 2, b"one", digest(b"jp-text")),
                           Change("hud", "data/test.arc", "text", 2, b"two", digest(b"jp-text"))])

    def test_font_round_trip_and_missing_page_rejected(self):
        header = bytearray(40)
        header[:8] = b"lfd\0\x03\0\0\0"
        glyph = struct.pack("<5I", 0x4E2D, 0x1200, 0x10010, 14, 0)
        page = bytes(36)
        data = encode_font(header, {0x4E2D: glyph}, [(page, "font_page")], bytes(4))
        glyphs, pages, tail = parse_font(data)
        self.assertEqual(glyphs, {0x4E2D: glyph})
        self.assertEqual(pages[0][1], "font_page")
        self.assertEqual(tail, bytes(4))
        invalid = bytearray(data)
        struct.pack_into("<I", invalid, 44, 0x1201)
        with self.assertRaisesRegex(ValueError, "atlas page"):
            parse_font(invalid)

    def test_layout_applies_scale_to_japanese_geometry(self):
        before, offset = layout(20, 100)
        after, _ = layout(10, 50, 0x3F800301)
        jp, _ = layout(24, 120, 0x12C40301)
        context = SimpleNamespace(notes=[])
        result, fields = transfer(before, after, jp, context, "lyt/test")
        self.assertEqual(fields, 2)
        self.assertEqual(struct.unpack_from("<f", result, offset + 0x0C)[0], 12)
        self.assertEqual(struct.unpack_from("<f", result, offset + 0x18)[0], 60)
        self.assertEqual(result[56 + 0x1C:56 + 0x20], jp[56 + 0x1C:56 + 0x20])
        self.assertEqual(len(result), len(jp))

    def test_layout_unknown_changes_fail(self):
        before, offset = layout(20, 100)
        after = bytearray(before)
        struct.pack_into("<I", after, offset + 8, 42)
        with self.assertRaisesRegex(ValueError, "Unclassified"):
            transfer(before, bytes(after), before, SimpleNamespace(notes=[]), "lyt/test")

    def test_quest_reads_appended_text_and_rejects_invalid_pointer(self):
        data = bytearray(0x180)
        data[:8] = b"\xA0\0\0\0v005"
        struct.pack_into("<I", data, 0xBC, 0x140)
        struct.pack_into("<7I", data, 0x140, *([0x120] * 7))
        struct.pack_into("<7I", data, 0x120, *([0x100] * 7))
        data[0x100:0x104] = "中".encode("utf-16-le") + bytes(2)
        self.assertEqual(parse_quest(bytes(data), 7)[1], ["中"] * 7)
        data.extend("文".encode("utf-16-le") + bytes(2))
        struct.pack_into("<I", data, 0x120, 0x180)
        self.assertEqual(parse_quest(bytes(data), 7)[1][0], "文")
        struct.pack_into("<I", data, 0x120, 0xFFFFFFF0)
        with self.assertRaisesRegex(ValueError, "pointer"):
            parse_quest(bytes(data), 7)


if __name__ == "__main__":
    unittest.main()
