"""Checks for region-safe LMD text conversion, using small synthetic tables."""
import struct
import unittest

from .text import convert, parse


def make_lmd(rows):
    messages, opcodes, strings = [], [], []
    for key, texts, flags in rows:
        messages.append((key, flags | len(opcodes)))
        for text in texts:
            if opcodes and opcodes[-1][0] == 1:
                opcodes.append((11, 0, 0, 0))
            opcodes.append((1, len(strings), 0, 0))
            strings.append(text.encode("utf-16-le"))
        opcodes.append((22, 0, 0, 0))
    opcode_table = 36 + len(messages) * 8
    string_table = opcode_table + len(opcodes) * 16
    out = bytearray(string_table + len(strings) * 12)
    for i, row in enumerate(messages):
        struct.pack_into("<2I", out, 36 + i * 8, *row)
    for i, row in enumerate(opcodes):
        struct.pack_into("<4I", out, opcode_table + i * 16, *row)
    for i, value in enumerate(strings):
        struct.pack_into("<3I", out, string_table + i * 12, len(out), len(value) // 2, len(value) // 2)
        out.extend(value + bytes(2))
        out.extend(bytes(-len(out) % 4))
    name = len(out)
    out.extend(b"Test" + bytes(1))
    struct.pack_into("<9I", out, 0, 0x646D6C, 0x1010B, len(messages), len(opcodes), len(strings), 36, opcode_table, string_table, name)
    return bytes(out)


class TextConversionTests(unittest.TestCase):
    def test_preserves_japanese_structure_and_region_only_messages(self):
        us = make_lmd([(1, ["English"], 0x400000), (2, ["US only"], 0x400000)])
        mod = make_lmd([(1, ["中文😀"], 0x400000), (2, ["美版专属"], 0x400000)])
        jp = make_lmd([(1, ["日本語"], 0x1400000), (3, ["日版专属"], 0x400000)])
        data, stats = convert(mod, us, jp)
        before, after = parse(jp), parse(data)
        self.assertEqual(after.messages, before.messages)
        self.assertEqual(after.opcodes, before.opcodes)
        self.assertEqual([s.decode("utf-16-le") for s in after.strings], ["中文😀", "日版专属"])
        self.assertEqual(stats["source_only_messages"], 1)
        self.assertEqual(stats["japanese_only_messages"], 1)
        self.assertEqual(stats["changed_strings"], 1)

    def test_duplicate_message_hashes_keep_their_own_strings(self):
        us = make_lmd([(7, ["First"], 0x400000), (7, ["Second"], 0x400000)])
        mod = make_lmd([(7, ["第一"], 0x400000), (7, ["第二"], 0x400000)])
        jp = make_lmd([(7, ["一番"], 0x400000), (7, ["二番"], 0x400000)])
        data, stats = convert(mod, us, jp)
        self.assertEqual(parse(data).strings, tuple(s.encode("utf-16-le") for s in ["第一", "第二"]))
        self.assertEqual(stats["matched_messages"], 2)

    def test_unchanged_us_content_keeps_japanese_translation(self):
        us = make_lmd([(1, ["English"], 0x400000)])
        jp = make_lmd([(1, ["日本語"], 0x400000)])
        data, stats = convert(us, us, jp)
        self.assertEqual(data, jp)
        self.assertEqual(stats["changed_strings"], 0)

    def test_incompatible_control_flow_is_rejected(self):
        us = make_lmd([(1, ["English"], 0x400000)])
        mod = make_lmd([(1, ["中文", "下一页"], 0x800000)])
        jp = make_lmd([(1, ["日本語"], 0x400000)])
        with self.assertRaisesRegex(ValueError, "Incompatible Japanese"):
            convert(mod, us, jp)

    def test_invalid_string_pointer_and_encoding_are_rejected(self):
        data = bytearray(make_lmd([(1, ["text"], 0x400000)]))
        table = struct.unpack_from("<I", data, 28)[0]
        position = struct.unpack_from("<I", data, table)[0]
        bad_pointer = bytearray(data)
        struct.pack_into("<I", bad_pointer, table, len(data) + 4)
        with self.assertRaisesRegex(ValueError, "bounds"):
            parse(bytes(bad_pointer))
        data[position:position + 2] = bytes([0, 0xD8])
        with self.assertRaisesRegex(ValueError, "UTF-16"):
            parse(bytes(data))


if __name__ == "__main__":
    unittest.main()
