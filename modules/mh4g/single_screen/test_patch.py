"""Small regression checks for relocation and the independent MOD loading contract."""
import struct
import tempfile
from pathlib import Path
import unittest

import build_patch as patch
from recomp.arm import ArmTranslator
from recomp.insn import RET


class RelocationChecks(unittest.TestCase):
    def test_branch_cross_cave_and_backwards(self):
        for value in (0xEA000000, 0xEB000000, 0x1A000000):
            for source, target in ((0xE9F3C8, 0xE9FD3C), (0xE9FE08, 0xE9F250)):
                actual = patch.branch_word(value, source, target)
                self.assertEqual(actual >> 24, value >> 24)
                self.assertEqual(patch.branch_target(actual, source), target)
        with self.assertRaises(ValueError):
            patch.branch_word(0xEA000000, 0x100000, 0x4000000)
        with self.assertRaises(ValueError):
            patch.branch_word(0xEA000000, 0x100000, 0x100003)

    def test_ldr_vldr_adr_in_both_directions(self):
        address = 0xE9F400
        for value, kind in ((0xE59F0030, 'ldr'), (0xE51F0030, 'ldr'),
                            (0xED9F0A0C, 'vldr'), (0xED1F0A0C, 'vldr'),
                            (0xE28F0030, 'adr'), (0xE24F0030, 'adr')):
            self.assertEqual(patch.pc_reference(value, address)[0], kind)
            for delta in (-48, 48):
                target = address + 8 + delta
                actual = patch.relocate_pc(value, address, target, kind)
                self.assertEqual(patch.pc_reference(actual, address), (kind, target))
        with self.assertRaises(ValueError):
            patch.relocate_pc(0xE59F0000, address, address + 0x2000, 'ldr')
        with self.assertRaises(ValueError):
            patch.relocate_pc(0xED9F0A00, address, address + 9, 'vldr')

    def test_ips_runs_over_16bit_and_zero_bytes(self):
        original = bytes(140000)
        modified = b'\1' * 70000 + b'\0' * 100 + b'\2' * 69900
        ips = patch.ips_diff(original, modified)
        self.assertEqual(patch.code_mods.apply_ips(original, ips), modified)
        # IPS is an absolute write, so even an accidental repeated application cannot accumulate offsets.
        self.assertEqual(patch.code_mods.apply_ips(modified, ips), modified)
        self.assertGreater(len(patch.code_mods.ips_ranges(ips)), 2)

    def test_actual_folder_contract_replaces_then_patches_once(self):
        with tempfile.TemporaryDirectory(dir='D:/Temp/Codex', prefix='mh4g-single-screen-') as temporary:
            root = Path(temporary)
            (root / 'exefs').mkdir()
            (root / 'exefs' / 'code.bin').write_bytes(b'abcde')
            (root / 'exefs' / 'code.ips').write_bytes(patch.ips_diff(b'abcde', b'aBcDe'))
            actual, used = patch.code_mods.apply_folders(b'XXXXX', [str(root)])
            self.assertEqual(actual, b'aBcDe')
            self.assertEqual([Path(path).name for path in used], ['code.bin', 'code.ips'])

    def test_sprite_guard_replays_displaced_instruction_and_preserves_lr(self):
        scratch, guard = 0x10FD000, 0xE9FE20
        flags = scratch + 0xD00
        last_record = flags - 24
        self.assertEqual(scratch + 0x40 + 136 * 24, flags)
        valid = [scratch + 0x40 + index * 24 for index in range(137)]
        self.assertEqual(sum(pointer <= last_record for pointer in valid), 136)
        self.assertGreater(valid[-1], last_record)
        decoder = ArmTranslator(lambda _: last_record)
        ret = decoder.decode(guard + 8, 0x812FFF1E)
        self.assertEqual(ret.kind, RET)
        self.assertEqual(ret.cond, 8)  # HI: skip the transform once the backup buffer is full.
        load = decoder.decode(guard + 12, 0xE5943008)
        self.assertIn('R(4)', '\n'.join(load.body))


if __name__ == '__main__':
    unittest.main()
