"""Exercise the actual builder messages and optional Chinese catalog on a host JVM."""
from pathlib import Path
import json
import re
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/com/mh4u/port"


def static_strings(source):
    tokens = list(re.finditer(r'''//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*' ''', source, re.S | re.X))
    skip_until = -1
    for i, match in enumerate(tokens):
        if match.start() < skip_until or not match[0].startswith('"'):
            continue
        try:
            value = json.loads(match[0])
        except json.JSONDecodeError:
            continue  # Java-only escapes in binary/protocol strings are not launcher templates.
        end = match.end()
        for following in tokens[i + 1:]:
            if not following[0].startswith('"') or not re.fullmatch(r"\s*\+\s*", source[end:following.start()]):
                break
            try:
                value += json.loads(following[0])
            except json.JSONDecodeError:
                break
            end = following.end()
        skip_until = end
        yield match.start(), value


def main():
    literal = r'"(?:\\.|[^"\\])*"'
    all_keys = set()
    extras_count = 0
    for name in ("LauncherCoreZh.java", "LauncherExtrasZh.java"):
        catalog = (JAVA / name).read_text(encoding="utf-8")
        entries = re.findall(r"case (" + literal + r"): return (" + literal + r");", catalog)
        keys = set()
        for key_literal, value_literal in entries:
            key, value = json.loads(key_literal), json.loads(value_literal)
            assert key not in keys, (name, key)
            keys.add(key)
            assert re.findall(r"%(?:\d+\$)?[-+ 0#,(]*\d*(?:\.\d+)?[a-zA-Z%]", key) == re.findall(
                r"%(?:\d+\$)?[-+ 0#,(]*\d*(?:\.\d+)?[a-zA-Z%]", value
            ), (name, key, value)
        all_keys.update(keys)
        if name == "LauncherExtrasZh.java":
            extras_count = len(keys)
    for path in JAVA.glob("*.java"):
        source = path.read_text(encoding="utf-8")
        for start, value in static_strings(source):
            if re.search(r"LauncherLocale\.(?:text|format)\(\s*$", source[max(0, start - 100):start]):
                assert value in all_keys, (path.name, source.count("\n", 0, start) + 1, value)

    jdk = Path("D:/Tools/Java/jdk-17.0.21.9-hotspot/bin")
    javac = str(jdk / "javac.exe") if (jdk / "javac.exe").is_file() else shutil.which("javac")
    java = str(jdk / "java.exe") if (jdk / "java.exe").is_file() else shutil.which("java")
    assert javac and java, "A JDK is required"
    scratch = Path("D:/Temp/Codex/launcher-extras-locale-tests")
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        folder = Path(tmp)
        package = folder / "com/mh4u/port"
        package.mkdir(parents=True)
        android = folder / "android/content"
        android.mkdir(parents=True)
        (android / "Context.java").write_text(
            "package android.content; public class Context { public final java.io.File home; "
            "public Context(java.io.File home) { this.home = home; } }", encoding="utf-8"
        )
        for name in ("LauncherExtrasZh", "LauncherLocale", "LauncherLanguage", "BuilderText"):
            shutil.copyfile(JAVA / (name + ".java"), package / (name + ".java"))
        shutil.copyfile(ROOT / "android/app/src/combined/java/com/mh4u/port/GameProfile.java", package / "GameProfile.java")
        (package / "AppHome.java").write_text(
            "package com.mh4u.port; final class AppHome { "
            "static java.io.File home(android.content.Context c) { return c.home; } }", encoding="utf-8"
        )
        (package / "BuilderService.java").write_text(
            'package com.mh4u.port; final class BuilderService { '
            'static final String[] STAGES = {"tools","extract","recompile","compile","install"}; '
            'static final class Job { String stage="", detail="", status=""; long done,total; float batteryC; } }',
            encoding="utf-8"
        )
        (package / "BuilderTools.java").write_text(
            'package com.mh4u.port; final class BuilderTools { '
            'static final class Tool { String version="test"; } '
            'static final Tool PYTHON=new Tool(), ZIG=new Tool(); }', encoding="utf-8"
        )
        (package / "LocaleCheck.java").write_text(r'''
package com.mh4u.port;
import android.content.Context;
import java.io.File;
import java.nio.file.Files;
import java.util.Locale;
public final class LocaleCheck {
    static Context context;
    static void language(String language) throws Exception {
        Files.writeString(new File(context.home, "mh4u-app.ini").toPath(), "[Interface]\nLanguage=" + language + "\n");
        LauncherLocale.refresh(context);
    }
    static void check(boolean okay) { if (!okay) throw new AssertionError(); }
    public static void main(String[] args) throws Exception {
        context = new Context(new File(args[0]));
        Locale.setDefault(Locale.US);
        language("zh-CN");
        check(LauncherLocale.zh() && !LauncherLocale.es());
        check(BuilderText.stage("compile", false).equals("编译"));
        check(BuilderText.minutes(62000, false).equals("1 分 02 秒"));
        check(BuilderText.minutes(3000, false).equals("3 秒"));
        BuilderService.Job job = new BuilderService.Job();
        job.status = "paused-hot"; job.batteryC = 44;
        String hot = BuilderText.status(job, false);
        check(hot.contains("温度过高") && hot.contains("44 °C") && hot.contains("降温"));
        job.status = "running"; job.stage = "tools"; job.detail = "download:python";
        job.done = 2L << 20; job.total = 4L << 20;
        check(BuilderText.status(job, false).equals("正在下载 Python test: 2 / 4 MB"));
        job.stage = "compile"; job.done = 12; job.total = 30;
        check(BuilderText.status(job, false).equals("编译: 12 / 30 个文件"));
        GameProfile.use("mh4g");
        String jp = BuilderText.failure("version", "", false);
        check(jp.contains("MH4G") && jp.contains("1.2") && jp.contains("汉化") && !jp.contains("1.3.0"));
        GameProfile.use("mh4u");
        String us = BuilderText.failure("version", "", false);
        check(us.contains("美版 1.3.0") && us.contains("欧版 1.1.0"));
        String move = String.format(Locale.ROOT, LauncherLocale.text("can't move %s to %s"), "D:/a", "D:/b");
        check(move.equals("无法将 D:/a 移动到 D:/b"));
        check(LauncherLocale.text("not in the optional catalog").equals("not in the optional catalog"));
        Locale.setDefault(Locale.SIMPLIFIED_CHINESE);
        language("en");
        check(!LauncherLocale.zh() && !LauncherLocale.es());
        check(BuilderText.stage("compile", false).equals("Compile"));
        GameProfile.use("mh4g");
        check(BuilderText.failure("version", "", false).contains("Japanese MH4G"));
        language("es");
        check(LauncherLocale.es() && !LauncherLocale.zh());
        check(BuilderText.stage("compile", true).equals("Compilar"));
        check(BuilderText.failure("version", "", true).contains("MH4G japonés"));
    }
}
''', encoding="utf-8")
        classes = folder / "classes"
        classes.mkdir()
        subprocess.run([javac, "-encoding", "UTF-8", "-d", str(classes), *map(str, folder.rglob("*.java"))], check=True)
        subprocess.run([java, "-cp", str(classes), "com.mh4u.port.LocaleCheck", str(folder)], check=True)
    print(f"Launcher extras: {extras_count} unique templates, all {len(all_keys)} Java catalog keys, format arguments, Chinese dynamic builder text, US/JP and en/es PASS")


if __name__ == "__main__":
    main()
