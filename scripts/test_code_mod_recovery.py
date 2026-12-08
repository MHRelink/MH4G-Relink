#!/usr/bin/env python3
"""Exercise Android's actual code-mod recovery with synthetic files; no device or game data."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_jpn_files import block

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "android/app/src/main/java/com/mh4u/port/LogShareActivity.java"


def main():
    source = SOURCE.read_text(encoding="utf-8")
    methods = block(source, "private boolean codeModsOff(")
    java = r'''import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

public class CodeModRecoveryCheck {
    static final String TAG = "test";
    static class Log {
        static void i(String tag, String message) {}
        static void e(String tag, String message) {}
    }
    File mods;
    File modsDir() { return mods; }
    METHODS

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }
    static Path file(Path root, String relative, String content) throws IOException {
        Path path = root.resolve(relative);
        Files.createDirectories(path.getParent());
        return Files.writeString(path, content, StandardCharsets.UTF_8);
    }
    static Map<String, String> snapshot(Path root) throws IOException {
        Map<String, String> files = new TreeMap<>();
        if (!Files.exists(root)) return files;
        try (var paths = Files.walk(root)) {
            for (Path p : paths.filter(Files::isRegularFile).toList()) {
                String relative = root.relativize(p).toString().replace(File.separatorChar, '/');
                if (!relative.equals("mods/load_order.txt"))
                    files.put(relative, Base64.getEncoder().encodeToString(Files.readAllBytes(p)));
            }
        }
        return files;
    }
    static boolean recover(Path root) {
        CodeModRecoveryCheck activity = new CodeModRecoveryCheck();
        activity.mods = root.resolve("mods").toFile();
        return activity.codeModsOff();
    }
    static String order(Path root) throws IOException {
        return Files.readString(root.resolve("mods/load_order.txt"), StandardCharsets.UTF_8);
    }
    static void unchanged(Path root, Map<String, String> before) throws IOException {
        check(snapshot(root).equals(before), "mod/source/save files changed: " + root);
    }
    public static void main(String[] args) throws Exception {
        Path root = Path.of(args[0]);
        Path missing = root.resolve("missing");
        check(!recover(missing), "missing mods directory must fail");
        check(!Files.exists(missing), "missing directory was created");

        Path first = root.resolve("no-order");
        file(first, "mods/chinese-4g-single-screen/exefs/code.ips", "PATCH-test");
        file(first, "mods/chinese-4g-single-screen/romfs/data/test.arc", "romfs");
        file(first, "mods/key-quest-marks/romfs/data/icon.arc", "icons");
        file(first, "game/mods/chinese-4g-single-screen/exefs/code.ips", "original source");
        file(first, "user/sdmc/save/user1", "save data");
        Map<String, String> before = snapshot(first);
        check(recover(first), "direct ExeFS mod was not disabled");
        check(order(first).equals("# off: chinese-4g-single-screen\n"), "wrong generated order");
        unchanged(first, before);
        String savedOrder = order(first);
        check(recover(first), "idempotent recovery failed");
        check(order(first).equals(savedOrder), "recovery added duplicate entries");
        unchanged(first, before);

        Path ordered = root.resolve("ordered");
        file(ordered, "mods/culprit/exefs/code.ips", "patch");
        file(ordered, "mods/previously-off/code.bin", "already off");
        file(ordered, "mods/textures/romfs/test.arc", "textures");
        file(ordered, "mods/other/romfs/test.arc", "other");
        file(ordered, "mods/.hidden/code.bin", "hidden");
        file(ordered, "mods/_work/code.ips", "work");
        file(ordered, "mods/load_order.txt",
             "# order\ntextures\n culprit \n# off: previously-off\nother\n# keep comment\n");
        before = snapshot(ordered);
        check(recover(ordered), "ordered recovery failed");
        check(order(ordered).equals("# order\ntextures\n# off: culprit\n# off: previously-off\nother\n# keep comment\n"),
              "enabled ROMFS mods, disabled entries, comments or ordering changed");
        unchanged(ordered, before);

        for (String patch : new String[] {"code.bin", "code.ips", "code.bps", "exheader.bin"}) {
            Path direct = root.resolve("root-" + patch);
            file(direct, "mods/root-code/" + patch, "code patch");
            before = snapshot(direct);
            check(recover(direct), "root code file not detected: " + patch);
            check(order(direct).equals("# off: root-code\n"), "root code remains enabled");
            unchanged(direct, before);
        }
        for (String title : new String[] {"000400000011D700", "0004000E0011D700",
                "0004000000126100", "0004000E00126100", "0004000000126300", "0004000E00126300"}) {
            Path wrapped = root.resolve("title-" + title);
            file(wrapped, "mods/wrapped/" + title + "/exefs/code.ips", "wrapped code");
            before = snapshot(wrapped);
            check(recover(wrapped), "title-wrapped code not detected: " + title);
            check(order(wrapped).equals("# off: wrapped\n"), "wrapped mod remains enabled");
            unchanged(wrapped, before);
        }

        Path romfs = root.resolve("romfs-only");
        file(romfs, "mods/textures/romfs/data/test.arc", "romfs");
        before = snapshot(romfs);
        check(!recover(romfs), "ROMFS-only mod was disabled");
        check(!Files.exists(romfs.resolve("mods/load_order.txt")), "unneeded order created");
        unchanged(romfs, before);

        Path blocked = root.resolve("write-failure");
        file(blocked, "mods/culprit/exefs/code.ips", "patch");
        file(blocked, "mods/load_order.txt/sentinel", "keep directory contents");
        before = snapshot(blocked);
        check(!recover(blocked), "failed write incorrectly reported success");
        unchanged(blocked, before);
        System.out.println("Android code-mod recovery checks passed");
    }
}'''.replace("METHODS", methods)
    java_home = Path(os.environ.get("JAVA_HOME", "D:/Tools/Java/jdk-17.0.21.9-hotspot"))
    javac = java_home / "bin/javac.exe"
    java_bin = java_home / "bin/java.exe"
    if not javac.is_file():
        javac = shutil.which("javac")
        java_bin = shutil.which("java")
    if not javac or not java_bin:
        raise SystemExit("Set JAVA_HOME to an existing JDK 17 or later.")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="code-mod-recovery-", dir=build) as temporary:
        work = Path(temporary)
        target = work / "CodeModRecoveryCheck.java"
        target.write_text(java, encoding="utf-8")
        subprocess.run([str(javac), "-encoding", "UTF-8", str(target)], check=True)
        subprocess.run([str(java_bin), "-cp", str(work), "CodeModRecoveryCheck", str(work / "fixtures")], check=True)


if __name__ == "__main__":
    main()
