"""Compile the native APK profile boundary and exercise both regions on the host."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    compiler = shutil.which("g++") or "D:/Tools/msys64/ucrt64/bin/g++.exe"
    scratch = Path(os.environ.get("TEMP", "D:/Temp/Codex")) / "mh4g-profile-tests"
    scratch.mkdir(parents=True, exist_ok=True)
    source = r'''
#include "android_profile.h"
#include <cassert>
#include <filesystem>
bool read(AndroidProfile& p, std::vector<std::string> args) {
    std::vector<char*> ptrs;
    for (auto& s : args) ptrs.push_back(s.data());
    return p.Read(static_cast<int>(ptrs.size()), ptrs.data());
}
int main(int argc, char** argv) {
    const std::vector<std::string> jp = {"app", "--app-name", "MH4G",
        "--app-version", "test", "--game-code", "libmh4g_code_native.so",
        "--save-marker", ".mh4g-in-use", "--game-titles", "0011d700"};
    AndroidProfile p;
    assert(read(p, jp));
    assert(p.display_name == "MH4G for Android");
    auto branded = jp;
    branded.insert(branded.end(), {"--display-name", "MH4G-Relink"});
    assert(read(p, branded));
    assert(p.display_name == "MH4G-Relink");
    assert(p.name == "MH4G");
    assert(p.Accepts(0x000400000011D700ULL));
    assert(p.Accepts(0x0004000E0011D700ULL));
    assert(!p.Accepts(0x0004000000126300ULL));
    assert(!p.Accepts(0x0004008C0011D700ULL));
    auto us = jp; us[2] = "MH4U"; us[6] = "libmh4u_code_native.so";
    us[8] = ".mh4u-in-use"; us[10] = "00126300,00126100";
    assert(read(p, us));
    assert(p.Accepts(0x0004000000126300ULL));
    assert(p.Accepts(0x0004000E00126100ULL));
    assert(!p.Accepts(0x000400000011D700ULL));
    for (const char* ids : {"", "0011d70", "0011d70Z", "0011d700,", ",0011d700"}) {
        auto bad = jp; bad[10] = ids; assert(!read(p, bad));
        assert(p.name == "MH4U");
    }
    for (const char* file : {"../lib.so", "dir\\lib.so", ".", ".."}) {
        auto bad = jp; bad[6] = file; assert(!read(p, bad));
    }
    auto bad = jp; bad.pop_back(); assert(!read(p, bad));
    bad = jp; bad[1] = "--unknown"; assert(!read(p, bad));
    assert(!read(p, {"app"}));
    auto scoped = jp; scoped.push_back("--data-subdir"); scoped.push_back("games/mh4g");
    assert(read(android_profile(), scoped));
    assert(android_profile_path("/app/files") == "/app/files/games/mh4g");
    for (const char* sub : {"../mh4u", "games/../mh4u", "games/", "games/mh4g/sub"}) {
        scoped.back() = sub; assert(!read(p, scoped));
    }
    scoped.back() = ""; assert(read(android_profile(), scoped));
    assert(android_profile_path("/app/files") == "/app/files");
    const std::string folder = argv[1];
    assert(android_prepared_title(folder) == 0);
    std::vector<unsigned char> header(0x208);
    uint64_t title = 0x000400000011D700ULL;
    for (int i = 0; i < 8; ++i) header[0x200+i] = (title >> (8*i)) & 255;
    { std::ofstream f(folder + "/exheader.bin", std::ios::binary);
      f.write(reinterpret_cast<char*>(header.data()), header.size()); }
    assert(android_prepared_title(folder) == title);
    { std::ofstream f(folder + "/exheader.bin", std::ios::binary); f << "short"; }
    assert(android_prepared_title(folder) == 0);
}
'''
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        folder = Path(tmp)
        cpp, exe = folder / "test.cpp", folder / "test.exe"
        cpp.write_text(source, encoding="utf-8")
        env = dict(os.environ)
        env["PATH"] = str(Path(compiler).resolve().parent) + os.pathsep + env.get("PATH", "")
        subprocess.run([compiler, "-std=c++17", "-I", str(root / "app_native"),
                        str(cpp), "-o", str(exe)], check=True, env=env)
        subprocess.run([str(exe), str(folder)], check=True, env=env)
    print("Native Android profile: US/JP isolation, invalid input, prepared headers PASS")


if __name__ == "__main__":
    main()
