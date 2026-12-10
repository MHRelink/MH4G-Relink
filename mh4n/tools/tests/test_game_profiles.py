"""Independent launcher build inputs and outputs, with synthetic containers only."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "android"))
import build_game
import game_profiles
import game_version
import pc_build
import phone_build

USA = 0x0004000000126300
EUR = 0x0004000000126100
JPN = 0x000400000011D700
UPDATE = 0x0000000E00000000


class GameProfilesTest(unittest.TestCase):
    def setUp(self):
        temp_root = TOOLS.parents[1] / "build" / "profile-tests"
        temp_root.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=temp_root)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def container(self, name, title):
        header = bytearray(0x200)
        header[0x100:0x104] = b"NCCH"
        struct.pack_into("<Q", header, 0x118, title)
        path = self.root / name
        path.write_bytes(header)
        return str(path)

    def test_title_and_output_boundaries(self):
        for title, profile in ((USA, "mh4u"), (EUR, "mh4u"), (JPN, "mh4g")):
            for program in (title, title | UPDATE):
                with self.subTest(program=hex(program)):
                    self.assertEqual(game_profiles.require_program(None, program), profile)
                    self.assertEqual(build_game.android_library_name(program, True), f"lib{profile}_code_native.so")
                    self.assertEqual(build_game.android_library_name(program, True, True), f"lib{profile}_code_native_det.so")
            self.assertEqual(build_game.pc_library_name(profile=profile), f"{profile}_code_native.dll")
            self.assertEqual(build_game.pc_library_name(True, profile), f"{profile}_code_native_det.dll")
        for profile, title in (("mh4u", JPN), ("mh4g", USA)):
            with self.assertRaises(ValueError):
                game_profiles.require_program(profile, title)
        with self.assertRaises(ValueError):
            game_profiles.profile_for_program(0x000500000011D700)
        with self.assertRaises(ValueError):
            game_profiles.library_name("other", android=True)
        self.assertEqual(build_game.android_library_name(JPN), f"{JPN:016X}.so")

    def test_container_romfs_cannot_cross_regions(self):
        jp = self.container("jp.cxi", JPN)
        us = self.container("us.cxi", USA)
        eu = self.container("eu.cxi", EUR)
        self.assertEqual(build_game.dump_program_id(jp), JPN)
        build_game.check_romfs_titles([jp], JPN | UPDATE)
        for source, title in ((jp, USA), (us, JPN), (eu, USA)):
            with self.subTest(source=source, title=title), self.assertRaises(ValueError):
                build_game.check_romfs_titles([source], title)
        raw = self.root / "romfs.bin"
        raw.write_bytes(b"IVFC" + bytes(0x200))
        self.assertIsNone(build_game.dump_program_id(str(raw)))
        build_game.check_romfs_titles([str(raw)], JPN)

    def test_optional_japanese_inputs_do_not_affect_us_id(self):
        for name in build_game.id_files("mh4g"):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(build_game.ROOT) / name, target)
        us = build_game.code_library_id(root=str(self.root), profile="mh4u")
        jp = build_game.code_library_id(root=str(self.root), profile="mh4g")
        self.assertNotEqual(us, jp)
        self.assertNotEqual(us, build_game.code_library_id(root=str(self.root), pc=True, profile="mh4u"))
        for name in game_profiles.PROFILES["mh4g"]["id_files"]:
            with (self.root / name).open("ab") as f:
                f.write(b"\n# changed Japanese input\n")
        self.assertEqual(us, build_game.code_library_id(root=str(self.root), profile="mh4u"))
        self.assertNotEqual(jp, build_game.code_library_id(root=str(self.root), profile="mh4g"))
        for name in game_profiles.PROFILES["mh4g"]["id_files"]:
            (self.root / name).unlink()
        self.assertEqual(us, build_game.code_library_id(root=str(self.root), profile="mh4u"))
        with self.assertRaises(FileNotFoundError):
            build_game.code_library_id(root=str(self.root), profile="mh4g")

    def test_instruction_cheat_module_changes_both_ids_and_can_be_removed(self):
        for name in build_game.id_files("mh4g"):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(build_game.ROOT) / name, target)
        baseline = {profile: build_game.code_library_id(root=str(self.root), profile=profile)
                    for profile in ("mh4u", "mh4g")}
        for name in build_game.OPTIONAL_ID_FILES:
            target = self.root / name
            if not target.is_file():
                continue
            original = target.read_bytes()
            target.write_bytes(original + b"\n/* module change */\n")
            for profile, previous in baseline.items():
                self.assertNotEqual(previous, build_game.code_library_id(root=str(self.root), profile=profile))
            target.write_bytes(original)
        for name in build_game.OPTIONAL_ID_FILES:
            (self.root / name).unlink(missing_ok=True)
        for profile in baseline:
            removed = build_game.code_library_id(root=str(self.root), profile=profile)
            self.assertRegex(removed, r"^[0-9a-f]{16}$")
            if any((Path(build_game.ROOT) / name).is_file() for name in build_game.OPTIONAL_ID_FILES):
                self.assertNotEqual(baseline[profile], removed)

    def test_optional_version_module_loads_for_main_config_only(self):
        main = self.root / "versions.json"
        module = self.root / "profiles" / "mh4g.json"
        module.parent.mkdir()
        main.write_text(json.dumps({"versions": [{"key": "us"}]}), encoding="utf-8")
        code = b"synthetic Japanese code"
        jp = {"key": "jp", "code_sha1": hashlib.sha1(code).hexdigest()}
        module.write_text(json.dumps({"versions": [jp]}), encoding="utf-8")
        custom = self.root / "custom.json"
        shutil.copyfile(main, custom)
        with patch.object(game_version, "VERSIONS", str(main)):
            self.assertEqual([v["key"] for v in game_version.load_versions()], ["us", "jp"])
            self.assertEqual(game_version.load_versions(str(main)), game_version.load_versions())
            self.assertEqual(build_game.check_version(None, code, str(main)), jp)
            self.assertEqual([v["key"] for v in game_version.load_versions(str(custom))], ["us"])
            module.write_text(json.dumps({"versions": [{"key": "us"}]}), encoding="utf-8")
            with self.assertRaises(game_version.VersionError):
                game_version.load_versions()
            module.unlink()
            self.assertEqual([v["key"] for v in game_version.load_versions()], ["us"])

    def test_compile_only_checks_real_translation_title_and_id(self):
        source = self.root / "src"
        source.mkdir()
        args = SimpleNamespace(native=True, deterministic=False, pc=False, profile="mh4g")
        current_id = build_game.code_library_id(profile="mh4g")
        for title, lib_id, valid in ((JPN, current_id, True), (JPN | UPDATE, current_id, True),
                                     (USA, current_id, False), (JPN, "0" * 16, False)):
            with self.subTest(title=hex(title), lib_id=lib_id):
                (source / "table.c").write_text(f"const u64 rc_title_id = 0x{title:016x}ull;\n", encoding="ascii")
                (source / game_version.SOURCE_NAME).write_text(
                    f'const char rc_library_id[] = "{lib_id}";\n', encoding="ascii")
                before = (source / game_version.SOURCE_NAME).read_bytes()
                if valid:
                    build_game.check_cached_translation(str(self.root), args, JPN)
                else:
                    with self.assertRaises(SystemExit):
                        build_game.check_cached_translation(str(self.root), args, JPN)
                self.assertEqual((source / game_version.SOURCE_NAME).read_bytes(), before)

    def test_installers_keep_other_launchers_library(self):
        for module, android in ((phone_build, True), (pc_build, False)):
            with self.subTest(module=module.__name__):
                source = self.root / module.__name__
                dest = source / "dest"
                dest.mkdir(parents=True)
                jp_name = game_profiles.library_name("mh4g", android=android)
                us_name = game_profiles.library_name("mh4u", android=android)
                (source / jp_name).write_bytes(b"Japanese game code")
                Path(build_game.id_path(str(source / jp_name))).write_text("jp-id\n", encoding="ascii")
                (dest / us_name).write_bytes(b"existing US game code")
                Path(build_game.id_path(str(dest / us_name))).write_text("us-id\n", encoding="ascii")
                self.assertEqual(module.install(str(source / jp_name), str(dest), "mh4g"), str(dest / jp_name))
                self.assertEqual((dest / jp_name).read_bytes(), b"Japanese game code")
                self.assertEqual((dest / us_name).read_bytes(), b"existing US game code")
                self.assertEqual(Path(build_game.id_path(str(dest / us_name))).read_text(), "us-id\n")
                with self.assertRaises(ValueError):
                    module.install(str(source / jp_name), str(dest), "mh4u")

    def test_phone_and_pc_reject_wrong_title_before_creating_work(self):
        jp = self.container("jp.cxi", JPN)
        for module in (phone_build, pc_build):
            work = self.root / module.__name__
            log = io.StringIO()
            with self.subTest(module=module.__name__), contextlib.redirect_stdout(log), \
                    contextlib.redirect_stderr(io.StringIO()), patch.object(build_game, "main") as build, \
                    patch.object(phone_build, "emit", side_effect=lambda line: log.write(line + "\n")):
                result = module.main(["--profile", "mh4u", "--update", jp, "--work", str(work),
                                      "--dest", str(self.root), "--cc", "unused"])
                self.assertEqual(result, 1)
                build.assert_not_called()
                self.assertFalse(work.exists())
                self.assertIn("MH4U cannot use title", log.getvalue())

    def test_phone_mod_selection_uses_requested_title(self):
        mods = self.root / "mods"
        for title, marker in ((USA, b"us"), (JPN, b"jp")):
            path = mods / f"{title:016X}" / "exefs"
            path.mkdir(parents=True)
            (path / "code.ips").write_bytes(marker)
        staged = self.root / "staged"
        phone_build.stage_mod(str(mods), str(staged), JPN | UPDATE)
        self.assertEqual((staged / "load" / "mods" / f"{JPN:016X}" / "exefs" / "code.ips").read_bytes(), b"jp")
        self.assertFalse((staged / "load" / "mods" / f"{USA:016X}").exists())
        self.assertTrue(phone_build.title_matches(f"{JPN | UPDATE:016X}", JPN))
        self.assertFalse(phone_build.title_matches(f"{USA:016X}", JPN))


if __name__ == "__main__":
    unittest.main()
