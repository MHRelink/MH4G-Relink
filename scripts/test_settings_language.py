"""Exercise the real settings catalog, locale selection and optional module removal."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    compiler = shutil.which("g++") or "D:/Tools/msys64/ucrt64/bin/g++.exe"
    scratch = Path("D:/Temp/Codex/settings-language-tests")
    scratch.mkdir(parents=True, exist_ok=True)
    source = r'''
#include "settings_language.h"
#include <cassert>
#include <cstring>
#include <iterator>
int main() {
    using namespace SettingsLanguage;
    assert(from_locale(nullptr) == English);
    assert(from_locale("en-US") == English);
    assert(from_locale("es", "MX") == Spanish);
    assert(from_locale("ES_es") == Spanish);
    assert(resolve(1, Spanish) == English);
    assert(resolve(2, English) == Spanish);
    assert(resolve(-1, Spanish) == English);
    assert(resolve(99, Spanish) == English);
    assert(!std::strcmp(keys[0], "auto"));
    assert(!std::strcmp(keys[1], "en"));
    assert(!std::strcmp(keys[2], "es"));
    assert(!std::strcmp(settings_text(English, "SETTINGS"), "SETTINGS"));
    assert(!std::strcmp(settings_text(Spanish, "SETTINGS"), "OPCIONES"));
    assert(!std::strcmp(settings_message(Spanish, "test", "prueba"), "prueba"));
    const char* unknown = "untranslated fallback";
    assert(settings_text(English, unknown) == unknown);
    assert(settings_text(Spanish, unknown) == unknown);
#if EXPECT_CHINESE
    static_assert(SETTINGS_HAS_ZH_CN);
    static_assert(std::size(keys) == 4);
    assert(!std::strcmp(keys[3], "zh-CN"));
    for (const char* tag : {"zh", "zh_CN", "zh-SG", "zh-Hans", "ZH_hans_cn"})
        assert(from_locale(tag) == SimplifiedChinese);
    assert(from_locale("zh", "CN") == SimplifiedChinese);
    for (const char* tag : {"zh-Hant", "zh_TW", "zh-HK", "zh-MO"})
        assert(from_locale(tag) == English);
    for (const char* region : {"TW", "HK", "MO"})
        assert(from_locale("zh", region) == English);
    assert(resolve(0, from_locale("zh_CN")) == SimplifiedChinese);
    assert(resolve(3, English) == SimplifiedChinese);
    assert(!std::strcmp(settings_text(SimplifiedChinese, "SETTINGS"), u8"设置"));
    assert(!std::strcmp(settings_message(SimplifiedChinese, "SETTINGS", "OPCIONES"), u8"设置"));
    assert(settings_text(SimplifiedChinese, unknown) == unknown);
#else
    static_assert(!SETTINGS_HAS_ZH_CN);
    static_assert(std::size(keys) == 3);
    assert(from_locale("zh_CN") == English);
    assert(resolve(3, English) == English);
    assert(settings_text(SimplifiedChinese, unknown) == unknown);
#endif
}
'''
    env = dict(os.environ)
    env["PATH"] = str(Path(compiler).resolve().parent) + os.pathsep + env.get("PATH", "")
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        folder = Path(tmp)
        cpp = folder / "test.cpp"
        cpp.write_text(source, encoding="utf-8")
        bare = folder / "without_chinese"
        bare.mkdir()
        for header in ("settings_locale.h", "settings_language.h"):
            shutil.copy2(root / "app_native" / header, bare / header)
        for enabled, include in ((1, root / "app_native"), (0, bare)):
            exe = folder / f"test_{enabled}.exe"
            subprocess.run([compiler, "-std=c++17", "-finput-charset=UTF-8",
                            "-fexec-charset=UTF-8", f"-DEXPECT_CHINESE={enabled}",
                            "-I", str(include), str(cpp), "-o", str(exe)], check=True, env=env)
            subprocess.run([str(exe)], check=True, env=env)
    print("Settings language: EN/ES/ZH, system locales, fallback, module removal PASS")


if __name__ == "__main__":
    main()
