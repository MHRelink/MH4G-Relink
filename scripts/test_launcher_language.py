"""Compile the real Java locale facade and exercise profile settings and optional catalogs."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    source = root / "android/app/src/main/java/com/mh4u/port"
    javac = shutil.which("javac") or "D:/Tools/Java/jdk-17.0.21.9-hotspot/bin/javac.exe"
    java = str(Path(javac).with_name("java.exe" if os.name == "nt" else "java"))
    scratch = Path("D:/Temp/Codex/launcher-language-tests")
    scratch.mkdir(parents=True, exist_ok=True)
    test = r'''
package com.mh4u.port;
import android.content.Context;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Locale;
public class LauncherLanguageTest {
    static void ini(Context context, String setting) throws Exception {
        context.home.mkdirs();
        Files.writeString(new File(context.home, "mh4u-app.ini").toPath(), setting, StandardCharsets.UTF_8);
    }
    public static void main(String[] args) throws Exception {
        boolean catalog = args[1].equals("true");
        for (String tag : new String[]{"zh", "zh-CN", "zh-SG", "zh-Hans", "zh-Hans-CN"})
            assert LauncherLanguage.automatic(Locale.forLanguageTag(tag)) == LauncherLanguage.CHINESE : tag;
        for (String tag : new String[]{"zh-Hant", "zh-TW", "zh-HK", "zh-MO", "en-US", "ja-JP"})
            assert LauncherLanguage.automatic(Locale.forLanguageTag(tag)) == LauncherLanguage.ENGLISH : tag;
        assert LauncherLanguage.automatic(Locale.forLanguageTag("es-MX")) == LauncherLanguage.SPANISH;
        Locale.setDefault(Locale.SIMPLIFIED_CHINESE);
        Context us = new Context(new File(args[0], "mh4u"));
        Context jp = new Context(new File(args[0], "games/mh4g"));
        LauncherLocale.refresh(us);
        assert LauncherLocale.zh();
        assert LauncherLocale.text("GAME FILES").equals(catalog ? "游戏文件" : "GAME FILES");
        ini(us, "[Interface]\nLanguage = en\n");
        // Text queries read the cached language until the next lifecycle refresh.
        assert LauncherLocale.zh();
        LauncherLocale.refresh(us);
        assert !LauncherLocale.zh() && !LauncherLocale.es();
        assert LauncherLocale.text("Close", "Cerrar").equals("Close");
        ini(jp, "[interface]\nlanguage=zh-CN\n[Other]\nLanguage=es\n");
        LauncherLocale.refresh(jp);
        assert LauncherLocale.zh();
        assert LauncherLocale.text("Unknown text").equals("Unknown text");
        if (catalog) {
            String dynamic = LauncherLocale.text("The files are no longer in ") + "/storage/怪猎4G"
                    + LauncherLocale.text(". Choose where they are now.");
            assert dynamic.equals("文件已不在 /storage/怪猎4G。请选择现在存放文件的位置。");
            assert LauncherLocale.format("SDL C/Java version mismatch (expected %s, got %s)", "unused", "3.4.18", "3.4.17")
                    .equals("SDL C/Java 版本不匹配（需要 3.4.18，实际为 3.4.17）");
        }
        LauncherLocale.refresh(us);
        assert !LauncherLocale.zh();
        ini(jp, "[Interface]\nLanguage = en\nLanguage = es\n");
        LauncherLocale.refresh(jp);
        assert LauncherLocale.es();
        assert LauncherLocale.text("Close", "Cerrar").equals("Cerrar");
        assert LauncherLocale.format("Folder: %s", "Carpeta: %s", "日本語").equals("Carpeta: 日本語");
        for (String setting : new String[]{"auto", "", "unknown"}) {
            ini(jp, "[Interface]\nLanguage=" + setting + "\n");
            LauncherLocale.refresh(jp);
            assert LauncherLocale.zh() : setting;
        }
        Locale.setDefault(Locale.forLanguageTag("zh-Hant-TW"));
        LauncherLocale.refresh(jp);
        assert !LauncherLocale.zh();
        ini(jp, "[Interface]\nLanguage=zh-CN\n");
        LauncherLocale.refresh(jp);
        assert LauncherLocale.zh();
    }
}
'''
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        folder = Path(tmp)
        context = folder / "Context.java"
        context.write_text("package android.content; public class Context { public final java.io.File home; "
                           "public Context(java.io.File home) { this.home = home; } }", encoding="utf-8")
        home = folder / "AppHome.java"
        home.write_text("package com.mh4u.port; final class AppHome { "
                        "static java.io.File home(android.content.Context c) { return c.home; } }", encoding="utf-8")
        harness = folder / "LauncherLanguageTest.java"
        harness.write_text(test, encoding="utf-8")
        for enabled in (True, False):
            output = folder / ("with_catalog" if enabled else "without_catalog")
            output.mkdir()
            sources = [source / "LauncherLanguage.java", source / "LauncherLocale.java", context, home, harness]
            if enabled:
                sources.append(source / "LauncherCoreZh.java")
            subprocess.run([javac, "-encoding", "UTF-8", "-d", str(output), *map(str, sources)], check=True)
            subprocess.run([java, "-ea", "-cp", str(output), "com.mh4u.port.LauncherLanguageTest",
                            str(folder / ("profile_on" if enabled else "profile_off")), str(enabled).lower()], check=True)
    print("Launcher language: EN/ES/ZH, auto, profile settings, refresh, dynamic paths, optional catalogs PASS")


if __name__ == "__main__":
    main()
