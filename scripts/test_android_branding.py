"""Check app branding stays separate from game identity without building an APK."""
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "android/app"
ANDROID = "{http://schemas.android.com/apk/res/android}"


class AndroidBrandingTests(unittest.TestCase):
    def test_flavor_names_keep_development_apps_distinct(self):
        for flavor, expected in (("combined", "MH4G-Relink"),
                                 ("mh4u", "MH4U"), ("mh4g", "MH4G")):
            with self.subTest(flavor=flavor):
                resources = ET.parse(APP / f"src/{flavor}/res/values/strings.xml")
                self.assertEqual(resources.find("string[@name='app_name']").text, expected)

    def test_relink_upgrades_existing_combined_install(self):
        gradle = (APP / "build.gradle").read_text(encoding="utf-8")
        combined = re.search(r"\bcombined\s*\{([^{}]*)\}", gradle).group(1)
        self.assertRegex(combined, r'applicationId\s+"com\.mh4u\.native"')
        self.assertRegex(combined, r"versionCode\s+28\b")
        self.assertRegex(combined, r'versionName\s+"1\.6"')
        version = (ROOT / "app_native/app_version.h").read_text(encoding="utf-8")
        self.assertIn('#define MH4U_APP_VERSION "1.6"', version)
        self.assertIn('namespace = "com.mh4u.port"', gradle)
        self.assertIn("signingConfig signingConfigs.local", gradle)

    def test_launcher_and_game_selector_follow_flavor_label(self):
        manifest = ET.parse(APP / "src/main/AndroidManifest.xml")
        application = manifest.find("application")
        self.assertEqual(application.get(ANDROID + "label"), "@string/app_name")
        launcher = application.find("activity[@" + ANDROID + "name='.GameSelectionActivity']")
        self.assertEqual(launcher.get(ANDROID + "label"), "@string/app_name")
        self.assertIsNotNone(launcher.find("intent-filter/category[@" + ANDROID
                                          + "name='android.intent.category.LAUNCHER']"))
        selection = (APP / "src/main/java/com/mh4u/port/GameSelectionActivity.java").read_text(encoding="utf-8")
        self.assertIn("getString(R.string.app_name)", selection)
        self.assertNotIn('"MH4U / MH4G"', selection)
        game = (APP / "src/main/java/com/mh4u/port/GameActivity.java").read_text(encoding="utf-8")
        self.assertIn('"--display-name", getString(R.string.app_name)', game)

    def test_per_game_shortcuts_keep_their_game_identity(self):
        source = (APP / "src/main/java/com/mh4u/port/ShortcutActivity.java").read_text(encoding="utf-8")
        self.assertIn("name.setText(GameProfile.NAME)", source)
        self.assertIn("if (label.isEmpty()) label = GameProfile.NAME", source)
        self.assertIn(".putExtra(GameSelectionActivity.EXTRA_PROFILE, GameProfile.PROFILE)", source)


if __name__ == "__main__":
    unittest.main()
