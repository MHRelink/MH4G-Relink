"""A MOD for the same separately loaded version must retain new rodata code."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_game


class ModRodataTest(unittest.TestCase):
    def test_same_version_exheader_preserves_rodata_routines(self):
        original = bytes(0x3000)
        modified = bytearray(original)
        modified[:4] = bytes.fromhex('0100a0e3')
        modified[0x1100:0x1118] = bytes.fromhex('1eff2fe1') * 6
        header = bytearray(0x800)
        for offset, address, size in ((0x10, 0x100000, 0x100),
                                      (0x20, 0x101000, 0x40),
                                      (0x30, 0x102000, 0x40)):
            struct.pack_into('<III', header, offset, address, 1, size)
        struct.pack_into('<Q', header, 0x200, 0x0004000000126300)
        version = {'key': 'synthetic_usa', 'name': 'Synthetic USA', 'target': True,
                   'program_id': '0004000000126300',
                   'code_sha1': hashlib.sha1(original).hexdigest(),
                   'segments': {'text': ['0x100000', '0x100'],
                                'rodata': ['0x101000', '0x40'],
                                'data': ['0x102000', '0x40'],
                                'bss': ['0x102040', '0x0']}}

        class ImageCaptured(Exception):
            pass

        def check_image(image, *args, **kwargs):
            self.assertTrue(image.in_text(0x101100),
                            'same-version MOD lost its rodata routine during version comparison')
            self.assertEqual(image.read32(0x101100), 0xE12FFF1E)
            raise ImageCaptured()

        def extract(_source, destination):
            destination = Path(destination)
            destination.mkdir(parents=True, exist_ok=True)
            (destination / 'code.bin').write_bytes(original)
            (destination / 'exheader.bin').write_bytes(header)

        with tempfile.TemporaryDirectory(prefix='mh4-mod-rodata-', dir='D:/Temp/Codex') as temporary:
            root = Path(temporary)
            versions = root / 'versions.json'
            versions.write_text(json.dumps({'versions': [version]}), encoding='utf-8')
            mod = root / 'mod'
            (mod / 'exefs').mkdir(parents=True)
            (mod / 'exefs/code.bin').write_bytes(modified)
            (mod / 'exheader.bin').write_bytes(header)
            with contextlib.redirect_stdout(io.StringIO()), \
                    patch.object(build_game.extract_ncch, 'extract', extract), \
                    patch.object(build_game.recompile, 'recompile', check_image), \
                    patch.object(build_game.recompile, 'load_entries', return_value={}), \
                    patch.object(build_game.recompile, 'load_hooks', return_value={}), \
                    patch.object(build_game.recompile, 'load_tunables', return_value={}), \
                    self.assertRaises(ImageCaptured):
                build_game.main(['--dump', str(root / 'unused.cia'), '--profile', 'mh4u',
                                 '--out', str(root / 'build'), '--versions', str(versions),
                                 '--game-mods', str(mod), '--translate-only'])


if __name__ == '__main__':
    unittest.main()
