#!/usr/bin/env python3
"""Exercise PC code-mod import and sync without rebuilding game code."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import os

ROOT = Path(__file__).resolve().parents[1]


def block(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth, end = 1, opening + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def main():
    source = (ROOT / "app_native/pc/pc_files.cpp").read_text(encoding="utf-8")
    helpers = "\n".join(block(source, signature) for signature in (
        "std::string Lower(", "bool IsDir(", "bool IsFile(", "std::vector<fs::path> Kids(",
        "std::string Name(", "fs::path Child(", "void DeleteTree(", "void WriteText(",
        "std::vector<std::string> Lines(", "void Log(", "bool IsTitle(", "bool IsOurs(",
        "bool IsModRoot(", "fs::path FindGameFolders(", "int Rank(", "fs::path FindRoot(",
        "void LowerParts(", "bool ChangesCode(", "std::string SafeName(", "std::set<std::string> GameFolderMods(",
        "std::string OneLine(", "void ImportResult(", "void ImportMod(",
        "fs::path TitleIn(", "fs::path ModRootIn(", "std::string Signature(", "void SyncMods("))
    code = r'''
#include <algorithm>
#include <cassert>
#include <cctype>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <set>
#include <string>
#include <vector>
namespace fs = std::filesystem;
namespace {
fs::path target_mods;
fs::path P(const std::string& s) { return fs::path(s); }
std::string U(const fs::path& p) { return p.string(); }
std::string GameTitle() { return "0011d700"; }
std::string ModTitle() { return "00040000" + GameTitle(); }
struct Fail { std::string code, detail; };
void CopyTree(const fs::path& from, const fs::path& to) {
    std::error_code ec;
    fs::create_directories(to.parent_path());
    fs::copy(from, to, fs::copy_options::recursive | fs::copy_options::overwrite_existing, ec);
    if (ec) throw Fail{"copy", ec.message()};
}
fs::path ModsDir() { return target_mods; }
void Unpack(const std::string&, const fs::path&) { assert(false); }
const char* const ROMFS_TOP[] = {"data", "eng", "fre", "ger", "ita", "spa", "jpn"};
HELPERS
}
static void file(const fs::path& p, const std::string& text = "x") {
    fs::create_directories(p.parent_path()); std::ofstream(p, std::ios::binary) << text;
}
static std::vector<std::string> lines(const fs::path& p) {
    std::vector<std::string> out; std::ifstream in(p);
    for (std::string s; std::getline(in, s);) { if (!s.empty() && s.back() == '\r') s.pop_back(); out.push_back(s); }
    return out;
}
static void check_japanese_bundle(const fs::path& root) {
    const fs::path game = root / "game", mods = game / "mods";
    file(mods / "load_order.txt", "single-screen\nmh4g-resources\n# off: optional-code\n");
    file(mods / "single-screen/exefs/code.ips");
    file(mods / "mh4g-resources/romfs/data/core.arc");
    file(mods / "optional-code/exefs/code.ips");
    file(mods / "unlisted-code/exefs/code.ips");
    target_mods = root / "home/user/load/mods";
    SyncMods(game.string());
    assert(fs::is_regular_file(target_mods / "single-screen/exefs/code.ips"));
    assert(fs::is_regular_file(target_mods / "mh4g-resources/romfs/data/core.arc"));
    assert((lines(target_mods / "load_order.txt") == std::vector<std::string>{
        "single-screen", "mh4g-resources", "# off: optional-code"}));
    assert(fs::is_regular_file(target_mods / "unlisted-code/exefs/code.ips"));

    const std::string user_choice = "# off: single-screen\nmh4g-resources\n";
    std::ofstream(target_mods / "load_order.txt", std::ios::binary | std::ios::trunc) << user_choice;
    SyncMods(game.string());
    std::ifstream selected(target_mods / "load_order.txt", std::ios::binary);
    assert(std::string(std::istreambuf_iterator<char>(selected), {}) == user_choice);

    target_mods = root / "preexisting-home/user/load/mods";
    fs::create_directories(target_mods);
    std::ofstream(target_mods / "load_order.txt") << "# off: single-screen\n";
    SyncMods(game.string());
    assert((lines(target_mods / "load_order.txt") == std::vector<std::string>{
        "# off: single-screen", "mh4g-resources", "# off: optional-code"}));

    const fs::path old_game = root / "legacy-game";
    file(old_game / "mods/code-without-config/exefs/code.ips");
    target_mods = root / "legacy-home/user/load/mods";
    SyncMods(old_game.string());
    const auto legacy_order = lines(target_mods / "load_order.txt");
    assert(legacy_order.empty());
    assert(fs::is_regular_file(target_mods / "code-without-config/exefs/code.ips"));
    std::ofstream(target_mods / "load_order.txt") << "# off: code-without-config\n";
    file(old_game / "mods/code-without-config/exefs/code.ips", "updated patch");
    SyncMods(old_game.string());
    assert((lines(target_mods / "load_order.txt") == std::vector<std::string>{"# off: code-without-config"}));

    const fs::path imported = root / "imported-code";
    file(imported / "exefs/code.ips", "patch");
    target_mods = root / "import-home/user/load/mods";
    ImportMod(imported.string(), true);
    assert(fs::is_regular_file(target_mods / "imported-code/exefs/code.ips"));
    assert(!fs::exists(target_mods / "load_order.txt"));
    assert((lines(target_mods / "import_result.txt") == std::vector<std::string>{"ok", "imported-code", "1"}));
    std::ofstream(target_mods / "load_order.txt") << "# off: imported-code\n";
    ImportMod(imported.string(), true);
    assert((lines(target_mods / "load_order.txt") == std::vector<std::string>{"# off: imported-code"}));
}
int main(int argc, char** argv) {
    assert(argc == 2);
    fs::path root(argv[1]); fs::remove_all(root); fs::create_directories(root);
    check_japanese_bundle(root);
    std::puts("PC game-folder mod sync checks passed");
}
'''.replace("HELPERS", helpers)
    compiler = shutil.which("g++") or str(Path("D:/Tools/msys64/ucrt64/bin/g++.exe"))
    if not Path(compiler).is_file():
        raise RuntimeError("A C++20 compiler is required for PC mod sync checks")
    parent = ROOT / "build" / "test-pc-mod-sync"
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as temporary:
        work = Path(temporary)
        cpp, exe = work / "mod_sync.cpp", work / ("mod_sync.exe" if __import__("os").name == "nt" else "mod_sync")
        cpp.write_text(code, encoding="utf-8")
        env = os.environ.copy()
        env["PATH"] = str(Path(compiler).parent) + os.pathsep + env.get("PATH", "")
        result = subprocess.run([compiler, "-std=c++20", str(cpp), "-o", str(exe)],
                                text=True, capture_output=True, env=env)
        if result.returncode:
            raise RuntimeError(f"compile exit {result.returncode}; stdout={result.stdout!r}; stderr={result.stderr!r}")
        subprocess.run([str(exe), str(work / "fixture")], check=True, env=env)


if __name__ == "__main__":
    main()
