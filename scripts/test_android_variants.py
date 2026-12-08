#!/usr/bin/env python3
"""Run each Android source set's game policy using the real Java class; no SDK or game data."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    java_home = Path(os.environ.get("JAVA_HOME", "D:/Tools/Java/jdk-17.0.21.9-hotspot"))
    javac, java = java_home / "bin/javac.exe", java_home / "bin/java.exe"
    if not javac.is_file():
        javac, java = shutil.which("javac"), shutil.which("java")
    if not javac or not java:
        raise SystemExit("Set JAVA_HOME to an existing JDK 17 or later.")
    source = '''package com.mh4u.port;
import java.util.Arrays;
import java.io.File;
public final class VariantCheck {
    public static void main(String[] args) {
        boolean combined = args[0].equals("combined");
        check(Arrays.equals(GameProfile.PROFILES, combined ? new String[]{"mh4u", "mh4g"}
                                                          : new String[]{args[0]}));
        if (combined) {
            current("mh4u"); current("mh4g"); current("mh4u");
        } else current(args[0]);
        String before = GameProfile.PROFILE;
        try { GameProfile.use("invalid"); throw new AssertionError(); }
        catch (IllegalArgumentException expected) { check(GameProfile.PROFILE.equals(before)); }
        System.out.println(args[0] + ": identity, selection, own region, update and foreign-title rejection passed");
    }
    static void current(String profile) {
        GameProfile.use(profile);
        boolean jpn = profile.equals("mh4g");
        String name = jpn ? "MH4G" : "MH4U";
        check(GameProfile.PROFILE.equals(profile));
        check(GameProfile.NAME.equals(name));
        check(GameProfile.nameOf(profile).equals(name));
        check(GameProfile.LIBRARY.equals("lib" + profile + "_code_native.so"));
        check(GameProfile.SAVE_SUB.equals(name + " save"));
        check(GameProfile.SAVE_MARKER.equals("." + profile + "-in-use"));
        File original = new File("existing-mh4u-data");
        File selected = AppHome.profileRoot(original);
        check(selected.equals(jpn ? new File(original, "games/mh4g") : original));
        check(AppHome.profileRoot(original).equals(selected));
        check(GameProfile.TITLE.equals(jpn ? "000400000011D700" : "0004000000126300"));
        check(GameProfile.SAVE_TITLE.equals(jpn ? "0011d700" : "00126300"));
        check(Arrays.equals(GameProfile.TITLES, jpn ? new String[]{"0011d700"}
                                                    : new String[]{"00126300", "00126100"}));
        for (long high : new long[]{0x00040000L, 0x0004000EL}) {
            check(GameProfile.accepts((high << 32) | 0x0011d700L) == jpn);
            check(GameProfile.accepts((high << 32) | 0x00126300L) == !jpn);
            check(GameProfile.accepts((high << 32) | 0x00126100L) == !jpn);
            check(!GameProfile.accepts((high << 32) | 0x0011d701L));
        }
        for (long low : new long[]{0x0011d700L, 0x00126300L, 0x00126100L}) {
            check(!GameProfile.accepts(low));
            check(!GameProfile.accepts(0x0004008C00000000L | low));
            check(!GameProfile.accepts(0x0004000200000000L | low));
        }
        check(!GameProfile.accepts(-1L));
    }
    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
}
'''
    home_source = (ROOT / "android/app/src/main/java/com/mh4u/port/AppHome.java").read_text(encoding="utf-8")
    start = home_source.index("static File profileRoot(")
    end = home_source.index("\n    }", start) + len("\n    }")
    source += "\nclass AppHome {\n" + home_source[start:end] + "\n}\n"
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="android-variants-", dir=build) as temporary:
        work = Path(temporary)
        harness = work / "VariantCheck.java"
        harness.write_text(source, encoding="utf-8")
        for profile in ("mh4u", "mh4g", "combined"):
            output = work / profile
            output.mkdir()
            policy = ROOT / "android/app/src" / profile / "java/com/mh4u/port/GameProfile.java"
            subprocess.run([str(javac), "-encoding", "UTF-8", "-d", str(output), str(policy), str(harness)], check=True)
            subprocess.run([str(java), "-cp", str(output), "com.mh4u.port.VariantCheck", profile], check=True)


if __name__ == "__main__":
    main()
