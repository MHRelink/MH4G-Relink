#!/usr/bin/env python3
"""Exercise the PC's real folder/profile rules with synthetic title containers."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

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
    launcher = (ROOT / "app_native/pc/pc_launcher.cpp").read_text(encoding="utf-8")
    builder = (ROOT / "app_native/pc/pc_builder.cpp").read_text(encoding="utf-8")
    main_source = (ROOT / "app_native/pc/pc_main.cpp").read_text(encoding="utf-8")
    files_source = (ROOT / "app_native/pc/pc_files.cpp").read_text(encoding="utf-8")
    functions = "\n".join(block(launcher, signature) for signature in (
        "std::string Describe(", "std::string Lower(", "std::string FirstWord(",
        "PcGameFolder pc_look_at_folder("))
    functions += "\n" + block(builder, "bool has_code(")
    functions += "\n" + "\n".join(block(builder, signature) for signature in (
        "std::string code_mods(", "std::filesystem::path u8path(", "std::vector<PcbMods> pcb_mod_choices("))
    path_functions = "\n".join(block(main_source, signature) for signature in (
        "std::string Trimmed(", "bool FindPaths(", "void ReloadSaves() {"))
    save_functions = "\n".join(block(files_source, signature) for signature in (
        "std::string GameTitle(", "SaveInfo DescribeSave(", "void CopySave("))
    assert 'L"--profile", profile' in builder
    assert "pc_profile().tools_zip" in builder and "pc_profile().library_id" in builder
    assert "checked.library_problem" in block(builder, "bool pcb_start(")
    assert 'std::string pipeline_root = user;' in main_source
    assert 'pipeline_root = local' not in main_source
    assert '"/cheats/" + pc_profile().key' in main_source
    for relative in ("app_native/pc/pc_main.cpp", "app_native/android_main.cpp"):
        startup = (ROOT / relative).read_text(encoding="utf-8")
        assert "code_mod || (run_on && content_has_native_single_screen(content_title()))" in startup
        assert "on && !touch_start_set && content_has_native_single_screen(content_title())" in startup
        assert "content_title() == kContentTitle" not in startup
    settings = (ROOT / "app_native/settings_panel.cpp").read_text(encoding="utf-8")
    assert "if (!code_mod) ui_set_one_screen(is_on(d.single_screen) && content_has_native_single_screen(content_title()))" in settings
    for signature in ("fs::path Backup(", "std::pair<std::string, std::string> ApplySaveImport(",
                      "void ExportSave(", "void ApplyExtra("):
        assert 'if (t != GameTitle()) continue;' in block(files_source, signature)
    code = r'''
#include <algorithm>
#include <cassert>
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cwchar>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <memory>
#include <map>
#include <string>
#include <vector>
#define MH4U_PC_CODE_ID "1111111111111111"
#define MH4G_PC_CODE_ID "2222222222222222"
#include "../app_version.h"
#include "pc_profile.h"
#include "pc_app.h"
#include "pc_builder.h"
#include "content.h"
#include "settings_locale.h"
int current_language = 0;
int settings_language() { return current_language; }
namespace fs = std::filesystem;
namespace mh4n::utf8 {
fs::path PathFromUtf8(const std::string& p) { return fs::path(p); }
std::string PathToUtf8(const fs::path& p) { return p.string(); }
std::wstring ToWide(const std::string& s) { return std::wstring(s.begin(), s.end()); }
}
namespace mh4n::fs {
struct PositionedFile {
    std::ifstream input;
    static std::unique_ptr<PositionedFile> Open(const std::string& p, std::string*) {
        auto file = std::make_unique<PositionedFile>();
        file->input.open(p, std::ios::binary);
        return file->input ? std::move(file) : nullptr;
    }
};
namespace dump {
struct Ncch { std::uint64_t program_id = 0; };
bool FindNcch(PositionedFile& f, Ncch* n, std::string*) {
    return bool(f.input.read(reinterpret_cast<char*>(&n->program_id), 8));
}
}
}
const char* SDL_getenv(const char*) { return nullptr; }
std::string pc_library_id_inside(const std::string&) { return ""; }
FUNCTIONS
PcPaths g_paths;
std::map<std::string, std::string> environment;
std::string Env(const char* key) { return environment[key]; }
void SetEnv(const char* key, const std::string& value) { environment[key] = value; }
const char* SDL_GetBasePath() { return "unused"; }
void MakeDirs(const std::string& p) { fs::create_directories(p); }
std::string FirstLine(const std::string& p) { std::ifstream in(p); std::string line; std::getline(in,line); return line; }
void WriteText(const std::string& p, const std::string& text) { std::ofstream(p) << text; }
int pc_message_screen(const std::string&, const std::string&, const std::vector<std::string>&,
                      const std::vector<std::string>&, bool, const char*) { return 0; }
void ReloadSaves();
PATH_FUNCTIONS
const char* const TITLES[] = {"00126300", "00126100", "0011d700"};
uint64_t program_id = 0;
uint64_t ProgramId() { return program_id; }
fs::path save_root;
fs::path SaveRoot() { return save_root; }
fs::path DataDir(const fs::path& root, const std::string& title) { return root / title / "data"; }
fs::path MetaFile(const fs::path& root, const std::string& title) { return root / title / "meta"; }
fs::path ExtDir(const fs::path& root, const std::string& title) { return root / title / "ext"; }
bool IsFile(const fs::path& p) { return fs::is_regular_file(p); }
bool IsDir(const fs::path& p) { return fs::is_directory(p); }
uint64_t SizeOf(const fs::path& p) { return IsFile(p) ? fs::file_size(p) : 0; }
fs::file_time_type TimeOf(const fs::path& p) { return fs::last_write_time(p); }
void DeleteTree(const fs::path& p) { fs::remove_all(p); }
void CopyTree(const fs::path& from, const fs::path& to) {
    fs::create_directories(to);
    fs::copy(from, to, fs::copy_options::recursive | fs::copy_options::overwrite_existing);
}
void CopyChecked(const fs::path& from, const fs::path& to) {
    fs::create_directories(to.parent_path()); fs::copy_file(from,to,fs::copy_options::overwrite_existing);
}
void Swap(const fs::path& from, const fs::path& to, const fs::path& aside) {
    fs::create_directories(to.parent_path());
    if(fs::exists(to)) { fs::create_directories(aside.parent_path()); fs::rename(to,aside); }
    fs::rename(from,to);
}
constexpr uint64_t kSystemSize = 512;
struct SaveInfo { bool valid = false; int hunters = 0; fs::file_time_type time = fs::file_time_type::min(); };
SAVE_FUNCTIONS
void title(const fs::path& p, uint64_t id) {
    fs::create_directories(p.parent_path());
    std::ofstream out(p, std::ios::binary);
    out.write(reinterpret_cast<const char*>(&id), sizeof id);
}
void file(const fs::path& p, const std::string& text = "") {
    fs::create_directories(p.parent_path());
    std::ofstream(p) << text;
}
int main(int argc, char** argv) {
    assert(argc == 2);
    assert(content_has_native_single_screen(0x0004000000126300ull));
    assert(content_has_native_single_screen(0x000400000011d700ull));
    assert(!content_has_native_single_screen(0x0004000000126100ull));
    assert(!content_has_native_single_screen(0x0004000e0011d700ull));
    assert(!content_has_native_single_screen(0));
    const fs::path root(argv[1]);
    environment["MH4U_HOME"] = root.string();
    char profile_g[] = "--profile=mh4g", profile_u[] = "--profile=mh4u", exe[] = "launcher";
    char* g_args[] = {exe,profile_g};
    char* u_args[] = {exe,profile_u};
    assert(FindPaths(2,g_args));
    const auto g_home = g_paths.home, g_user = g_paths.user;
    assert(fs::path(g_home) == root / "profiles/mh4g");
    assert(fs::path(g_user) == root / "profiles/mh4g/user");
    assert(g_paths.save_folder == g_user && g_paths.backups == g_home + "/save_backups");
    assert(_wgetenv(L"MH4G_RELINK_PROFILE") && std::wcscmp(_wgetenv(L"MH4G_RELINK_PROFILE"), L"mh4g") == 0);
    WriteText(g_home + "/save_folder.txt", (root / "custom-saves").string());
    ReloadSaves();
    assert(fs::path(g_paths.save_folder) == root / "custom-saves");
    assert(FindPaths(2,u_args));
    assert(fs::path(g_paths.home) == root / "profiles/mh4u");
    assert(g_paths.save_folder == g_paths.user && g_paths.user != g_user);
    assert(_wgetenv(L"MH4G_RELINK_PROFILE") && std::wcscmp(_wgetenv(L"MH4G_RELINK_PROFILE"), L"mh4u") == 0);
    assert(pc_select_profile("mh4u"));
    assert(pc_profile().accepts_title(0x0004000000126300ull));
    assert(pc_profile().accepts_title(0x0004000e00126100ull));
    assert(!pc_profile().accepts_title(0x000400000011d700ull));
    assert(!pc_profile().accepts_title(0x0004000200126300ull));
    assert(!pc_select_profile("unknown") && std::string(pc_profile().key) == "mh4u");
    const auto u = root / "u", g = root / "g", mixed = root / "mixed";
    title(u / "base.cci", 0x0004000000126300ull);
    title(u / "update.cia", 0x0004000e00126300ull);
    auto look = [&](const fs::path& p) { return pc_look_at_folder(p.string(), false); };
    auto f = look(u);
    assert(f.library_problem && f.problem.find("mh4u_code_native.dll") != std::string::npos);
    file(u / "mh4u_code_native.dll"); file(u / "mh4u_code_native.id", pc_profile().library_id);
    assert(look(u).problem.empty());
    file(u / "mh4u_code_native.id", "2222222222222222");
    assert(look(u).library_problem);
    file(u / "mh4u_code_native.id", pc_profile().library_id);
    title(u / "duplicate.cci", 0x0004000000126300ull);
    assert(!look(u).problem.empty() && !look(u).library_problem);
    fs::remove(u / "duplicate.cci");
    title(u / "extra-update.cia", 0x0004000e00126100ull);
    assert(!look(u).problem.empty() && !look(u).library_problem);
    fs::remove(u / "extra-update.cia");
    title(u / "update.cia", 0x0004000e00126100ull);
    assert(!look(u).problem.empty() && !look(u).library_problem);
    title(u / "update.cia", 0x0004000e00126300ull);
    fs::create_hard_link(u / "base.cci", u / "same-file.cci");
    assert(look(u).problem.empty());
    title(u / "japanese.cci", 0x000400000011d700ull);
    assert(look(u).problem.empty());
    title(g / "base.cci", 0x000400000011d700ull);
    title(g / "update.cia", 0x0004000e0011d700ull);
    file(g / "mh4u_code_native.dll"); file(g / "mh4u_code_native.id", pc_profile().library_id);
    assert(!look(g).problem.empty() && !look(g).library_problem);
    assert(pc_select_profile("mh4g"));
    assert(pc_profile().accepts_title(0x000400000011d700ull));
    assert(!pc_profile().accepts_title(0x0004000000126300ull));
    f = look(g);
    assert(f.library_problem && f.library.empty());
    assert(f.problem.find("mh4g_code_native.dll") != std::string::npos);
    file(g / "mh4g_code_native.dll"); file(g / "mh4g_code_native.id", pc_profile().library_id);
    assert(look(g).problem.empty());
    current_language = 2;
    assert(std::string(settings_text(2,"Choose folder")) == "选择文件夹");
    assert(std::string(settings_text(2,"Compile")) == "编译");
    fs::remove(g / "mh4g_code_native.dll");
    assert(look(g).problem.find("缺少游戏代码库") != std::string::npos);
    current_language = 0;
    file(mixed / "0004000000126300/exefs/code.ips");
    assert(!has_code(mixed));
    file(mixed / "0004000e0011D700/exefs/code.bin");
    assert(has_code(mixed));
    assert(pc_select_profile("mh4u") && has_code(mixed));
    fs::remove_all(mixed / "0004000000126300");
    assert(!has_code(mixed));
    file(mixed / "exefs/code.ips");
    assert(has_code(mixed));
    file(root / "builder-game/mods/code-mod/exefs/code.ips");
    const auto mod_choices = pcb_mod_choices((root / "builder-game").string(), (root / "builder-user").string());
    assert(mod_choices.size() == 2 && mod_choices.front().flag.empty());
    assert(mod_choices.back().flag == "--game-mods");
    save_root = root / "shared-saves";
    file(DataDir(save_root,"00126300") / "system", std::string(512,'u'));
    assert(pc_select_profile("mh4g"));
    assert(GameTitle() == "0011d700");
    program_id = 0x0004000000126300ull;
    assert(GameTitle() == "0011d700");
    program_id = 0x000400000011d700ull;
    assert(!DescribeSave(save_root).valid);
    file(DataDir(save_root,"0011d700") / "system", std::string(512,'g'));
    file(DataDir(save_root,"0011d700") / "user1", "hunter");
    assert(DescribeSave(save_root).valid && DescribeSave(save_root).hunters == 1);
    const auto destination = root / "shared-destination";
    file(DataDir(destination,"00126300") / "system", "keep-american");
    CopySave(save_root,destination);
    assert(FirstWord(DataDir(destination,"00126300") / "system") == "keep-american");
    assert(SizeOf(DataDir(destination,"0011d700") / "system") == 512);
    std::puts("PC game profile checks passed");
}
'''.replace("PATH_FUNCTIONS", path_functions).replace("SAVE_FUNCTIONS", save_functions).replace("FUNCTIONS", functions)
    compiler = os.environ.get("CXX") or shutil.which("g++")
    if not compiler:
        candidate = Path("D:/Tools/msys64/ucrt64/bin/g++.exe")
        if candidate.is_file():
            compiler = str(candidate)
    if not compiler:
        raise RuntimeError("A C++17 compiler is required for PC profile checks")
    environment = os.environ.copy()
    environment["PATH"] = str(Path(compiler).parent) + os.pathsep + environment.get("PATH", "")
    parent = ROOT / "build" / "test-pc-profiles"
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as temporary:
        work = Path(temporary)
        source, executable = work / "profiles.cpp", work / ("profiles.exe" if os.name == "nt" else "profiles")
        source.write_text(code, encoding="utf-8")
        subprocess.run([compiler, "-std=c++20", "-I", str(ROOT / "app_native/pc"), "-I", str(ROOT / "app_native"),
                        "-I", str(ROOT / "mh4n/native/src"), "-I", str(ROOT / "mh4n/native/include"), str(source),
                        "-o", str(executable)], check=True, env=environment)
        subprocess.run([str(executable), str(work / "files")], check=True, env=environment)


if __name__ == "__main__":
    main()
