"""Check byte preservation and rejection before any destination is created."""
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from repack import EXPECTED, EXTRAS, QUESTS, SDMC, SYSTEM, digest, repack


class RepackChecks(unittest.TestCase):
    def setUp(self):
        scratch = Path("D:/Temp/Codex")
        scratch.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="mh4g-distribution-test-", dir=scratch)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.zip"
        self.output = self.root / "converted"
        self.files = {name: bytes([i + 1]) * size
                      for i, (name, size) in enumerate(EXPECTED.items())}

    def write_source(self, rename=lambda name: name):
        with zipfile.ZipFile(self.source, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in self.files.items():
                archive.writestr(rename(f"4G 特典和配信/{SDMC}/{name}"), data)

    def test_all_bytes_preserved_and_output_not_overwritten(self):
        self.write_source()
        before = self.source.read_bytes()
        packed = repack(self.source, self.output)
        report = json.loads((self.output / "conversion.json").read_text(encoding="utf-8"))
        self.assertEqual(len(report["files"]), 10)
        for row in report["files"]:
            relative = row["source"].split(SDMC + "/")[1]
            for name in row["outputs"]:
                self.assertEqual((self.output / name).read_bytes(), self.files[relative])
        self.assertEqual(len(list((self.output / QUESTS).rglob("quest*"))), 5)
        self.assertEqual(len([p for p in (self.output / EXTRAS).rglob("*") if p.is_file()]), 8)
        self.assertEqual(len([p for p in (self.output / SYSTEM).rglob("*") if p.is_file()]), 2)
        with zipfile.ZipFile(packed) as archive:
            self.assertEqual(len(archive.namelist()), 18)
            self.assertIsNone(archive.testzip())
        for line in (self.output / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
            expected, name = line.split("  ", 1)
            self.assertEqual(digest((self.output / name).read_bytes()), expected)
        self.assertEqual(self.source.read_bytes(), before)
        with self.assertRaises(FileExistsError):
            repack(self.source, self.output)
        another = self.root / "another"
        another.with_suffix(".zip").write_bytes(b"existing ZIP")
        with self.assertRaises(FileExistsError):
            repack(self.source, another)
        self.assertFalse(another.exists())

    def test_bad_input_creates_no_output(self):
        for label, rename in [
                ("traversal", lambda n: "../" + n),
                ("wrong-region", lambda n: n.replace("000011D7", "00001263")),
                ("extra-root", lambda n: n.replace("4G 特典和配信/", "other/")
                 if n.endswith("system") else n)]:
            with self.subTest(label=label):
                self.write_source(rename)
                with self.assertRaises(ValueError):
                    repack(self.source, self.output)
                self.assertFalse(self.output.exists())
        name = next(iter(self.files))
        self.files[name] = b"wrong size"
        self.write_source()
        with self.assertRaises(ValueError):
            repack(self.source, self.output)
        del self.files[name]
        self.write_source()
        with self.assertRaises(ValueError):
            repack(self.source, self.output)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
