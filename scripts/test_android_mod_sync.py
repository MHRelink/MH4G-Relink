"""Run Android's actual mod sync against synthetic MH4G folders on the host JVM."""
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_jpn_files import block


ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/com/mh4u/port"


def main():
    source = (JAVA / "GameFolderActivity.java").read_text(encoding="utf-8")
    methods = "\n".join(block(source, signature) for signature in (
        "private void syncMods(", "private File titleIn(File dir)", "private static File titleIn(",
        "private static boolean isModRoot(", "private File modRootIn(", "private static File gameFoldersIn(",
        "private static String signature(", "private static void sign(", "private static List<String> readLines(",
        "private static void copyTree(", "private static void deleteTree("))
    test = r'''import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
public class ModSyncCheck {
    static final String MOD_TITLE = "000400000011D700";
    static final String[] ROMFS_TOP = {"data", "eng", "fre", "ger", "ita", "spa", "jpn"};
    File home;
    File userDir() { return home; }
    String modTitle() { return MOD_TITLE; }
    static class AppHome {
        static boolean writeText(File file, String text) {
            try { Files.writeString(file.toPath(), text); return true; }
            catch (IOException e) { return false; }
        }
    }
    METHODS
    static void check(boolean okay, String why) { if (!okay) throw new AssertionError(why); }
    static void file(Path root, String name, String content) throws IOException {
        Path file = root.resolve(name);
        Files.createDirectories(file.getParent());
        Files.writeString(file, content);
    }
    static String order(Path home) throws IOException {
        Path file = home.resolve("load/mods/load_order.txt");
        return Files.exists(file) ? Files.readString(file) : "";
    }
    public static void main(String[] args) throws Exception {
        Path root = Path.of(args[0]), game = root.resolve("game"), home = root.resolve("home");
        file(game, "mods/single-screen/000400000011D700/exefs/code.ips", "patch");
        file(game, "mods/resources/romfs/data/test.arc", "resources");
        file(game, "mods/optional-code/exefs/code.ips", "optional");
        file(game, "mods/unlisted-code/exefs/code.ips", "unlisted");
        file(game, "mods/load_order.txt", "single-screen\nresources\n# off: optional-code\n");
        ModSyncCheck sync = new ModSyncCheck();
        sync.home = home.toFile();
        sync.syncMods(game.toFile());
        check(Files.isRegularFile(home.resolve("load/mods/single-screen/exefs/code.ips")), "wrapped code not copied");
        check(Files.isRegularFile(home.resolve("load/mods/resources/romfs/data/test.arc")), "resources not copied");
        check(order(home).equals("single-screen\nresources\n# off: optional-code\n"), "source choices not inherited");
        check(!order(home).contains("# off: unlisted-code"), "new code mod disabled");
        String choice = "# off: single-screen\nresources\noptional-code\n";
        file(home, "load/mods/load_order.txt", choice);
        sync.syncMods(game.toFile());
        check(order(home).equals(choice), "existing user choices changed");
        Path existing = root.resolve("existing");
        file(existing, "load/mods/load_order.txt", "# off: single-screen\n");
        sync.home = existing.toFile();
        sync.syncMods(game.toFile());
        check(order(existing).equals("# off: single-screen\nresources\n# off: optional-code\n"), "preexisting choice overwritten");
        Path bareGame = root.resolve("bare-game"), bareHome = root.resolve("bare-home");
        file(bareGame, "mods/deep/wrapped/data/test.arc", "bare resources");
        file(bareGame, "mods/code/exefs/code.ips", "code");
        sync.home = bareHome.toFile();
        sync.syncMods(bareGame.toFile());
        check(Files.isRegularFile(bareHome.resolve("load/mods/deep/romfs/data/test.arc")), "bare resources not wrapped");
        check(Files.isRegularFile(bareHome.resolve("load/mods/code/exefs/code.ips")), "default code not copied");
        check(order(bareHome).isEmpty(), "new unlisted mods should use runtime default enabled");
        System.out.println("Android mod sync: enabled defaults, source order and existing choices PASS");
    }
}'''.replace("METHODS", methods)
    jdk = Path("D:/Tools/Java/jdk-17.0.21.9-hotspot/bin")
    javac = str(jdk / "javac.exe") if (jdk / "javac.exe").is_file() else shutil.which("javac")
    java = str(jdk / "java.exe") if (jdk / "java.exe").is_file() else shutil.which("java")
    assert javac and java, "An existing JDK is required"
    scratch = Path("D:/Temp/Codex/android-mod-sync-tests")
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as temporary:
        work = Path(temporary)
        target = work / "ModSyncCheck.java"
        target.write_text(test, encoding="utf-8")
        log = work / "android/util/Log.java"
        log.parent.mkdir(parents=True)
        log.write_text('package android.util; public class Log { '
                       'public static int w(String a,String b){return 0;} '
                       'public static int e(String a,String b){return 0;} }', encoding="utf-8")
        subprocess.run([javac, "-encoding", "UTF-8", "-d", str(work), str(target), str(log)], check=True)
        subprocess.run([java, "-cp", str(work), "ModSyncCheck", str(work / "fixtures")], check=True)


if __name__ == "__main__":
    main()
