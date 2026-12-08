"""MH4G's bounded native profile; addresses and synthetic inputs, no game data."""
import contextlib
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_game
import game_version
import recompile


class MH4GProfileTest(unittest.TestCase):
    def test_verified_profile_does_not_enable_mh4u_enhancements(self):
        versions = game_version.load_versions()
        version = game_version.find("jpn_mh4g_v120_cn", versions)
        self.assertTrue(game_version.buildable(version))
        self.assertFalse(game_version.buildable(game_version.find("jpn_mh4g_base_cn", versions)))
        self.assertEqual(game_version.port_table(version, game_version.load_port_addresses()), [
            (0x0010D934, 0x0010D934), (0x006442F8, 0x0062D8C0), (0x010571D4, 0x01037BFC)])
        root = Path(game_version.ROOT)
        hooks = recompile.load_hooks(str(root / "config/hooks.txt"))
        tunables = recompile.load_tunables(str(root / "config/tunables.txt"))
        with contextlib.redirect_stdout(io.StringIO()):
            _, actual_hooks, actual_tunables = build_game.translate_tables(version, {}, hooks, tunables)
        self.assertEqual(actual_hooks, {0x0062D8C0: "sMain::updateFrameTiming",
                                        0x00ACF458: "nLayout::objectConstants"})
        self.assertEqual(actual_tunables, {})
        with self.assertRaises(game_version.VersionError):
            game_version.port_table(version, [(0x006442F8, "timing")])
        with self.assertRaises(game_version.VersionError):
            build_game.translate_tables(version, {}, {}, {})

    def test_japanese_hook_allowlist_is_explicit_and_complete(self):
        version = game_version.find("jpn_mh4g_v120_cn", game_version.load_versions())
        hooks = {0x006442F8: "sMain::updateFrameTiming", 0x00AE65A4: "nLayout::objectConstants",
                 0x1234: "unverified"}
        legacy = dict(version)
        del legacy["native_hooks"]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(build_game.translate_tables(legacy, {}, hooks, {})[1],
                             {0x0062D8C0: "sMain::updateFrameTiming"})
        for names in (["sMain::updateFrameTiming", "missing"], ["nLayout::objectConstants"],
                      ["sMain::updateFrameTiming"] * 2, "sMain::updateFrameTiming", [1]):
            with self.subTest(names=names), self.assertRaises(game_version.VersionError):
                build_game.translate_tables(dict(version, native_hooks=names), {}, hooks, {})
        ambiguous = hooks.copy()
        ambiguous[0x5678] = "nLayout::objectConstants"
        with self.assertRaises(game_version.VersionError):
            build_game.translate_tables(version, {}, ambiguous, {})

    def test_usa_tables_remain_unchanged(self):
        usa = game_version.find("usa_v130", game_version.load_versions())
        entries, hooks, tunables = {1: "entry"}, {2: "hook"}, {3: (400, "rows")}
        self.assertEqual(build_game.translate_tables(usa, entries, hooks, tunables), (entries, hooks, tunables))
        self.assertEqual(game_version.port_table(usa, []), [])

    def test_runtime_copy_matches_maps(self):
        self.assertEqual(Path(game_version.PORT_SHIFTS).read_text(encoding="utf-8"),
                         game_version.port_shifts_header())

    def test_source_only_cannot_compile_or_install(self):
        for conflict in ("--compile-only", "--install"):
            with self.subTest(conflict=conflict), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    build_game.main(["--dump", "unused.cia", "--translate-only", conflict])
                self.assertEqual(result.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
